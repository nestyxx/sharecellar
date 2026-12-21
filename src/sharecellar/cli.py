"""Command-line interface: ``sharecellar <command>``."""

from __future__ import annotations

import argparse
import base64
import getpass
import json
import logging
import os
import shutil
import sys
from pathlib import Path

from . import __version__
from .config import AppConfig, ConfigError, load_config
from .engine import planner
from .engine.restore import RestoreError, find_catalog, restore
from .graph.api import GraphError
from .report import audit as audit_report
from .service import Service
from .util import human_size

DEFAULT_CONFIG = os.environ.get("SHARECELLAR_CONFIG", "/config/config.yaml")


def _service(args: argparse.Namespace) -> Service:
    cfg = load_config(args.config)
    return Service(cfg)


def _operator() -> str:
    """Who is at the keyboard. In a container the uid often has no passwd entry (getuser fails)."""
    try:
        return getpass.getuser()
    except (KeyError, OSError):
        return f"uid:{os.getuid()}" if hasattr(os, "getuid") else "cli"


def _p(msg: str = "") -> None:
    print(msg, flush=True)


# ------------------------------------------------------------------ commands
def cmd_auth_check(args: argparse.Namespace) -> int:
    svc = _service(args)
    cfg = svc.cfg
    ok = True
    _p(f"ShareCellar {__version__} — mode: {cfg.effective_mode.upper()}")
    # 1. token
    try:
        from .graph.auth import TokenProvider

        token = TokenProvider(cfg).token()
        claims = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "=="))
        roles = claims.get("roles", [])
        _p(
            f"[ok] token acquired for tenant {claims.get('tid')} (app {claims.get('appid') or claims.get('azp')})"
        )
        _p(f"     application roles: {', '.join(roles) or 'none'}")
        if "Sites.Selected" not in roles and not {"Sites.Read.All", "Sites.ReadWrite.All"} & set(
            roles
        ):  # noqa: E501
            _p("[!!] neither Sites.Selected nor Sites.*.All is granted (admin consent missing?)")
            ok = False
        if {"Sites.Read.All", "Sites.ReadWrite.All", "Sites.FullControl.All"} & set(roles):
            _p("[!!] broad Sites.*.All permission found: prefer Sites.Selected (least privilege)")
    except Exception as exc:  # noqa: BLE001
        _p(f"[xx] authentication failed: {type(exc).__name__}: {exc}")
        return 2
    # 2. sites & libraries
    graph = svc.graph
    for site in cfg.sites:
        try:
            info = graph.resolve_site(site.url)
            drives = {d["name"].lower(): d for d in graph.list_drives(info["id"])}
            _p(f"[ok] site {site.url} -> '{info['name']}'")
            for lib in site.libraries:
                d = drives.get(lib.name.lower())
                if not d:
                    _p(
                        f"[xx]   library '{lib.name}' not found (available: {', '.join(x['name'] for x in drives.values())})"
                    )  # noqa: E501
                    ok = False
                    continue
                root = graph.get_item(d["id"], "root")
                q = graph.drive_quota(d["id"])
                _p(
                    f"[ok]   library '{lib.name}': readable; quota used {human_size(q.get('used', 0))}"
                    f" of {human_size(q.get('total', 0))}"
                    if root
                    else f"[xx]   cannot read '{lib.name}'"
                )  # noqa: E501
        except GraphError as exc:
            _p(f"[xx] site {site.url}: {exc}")
            ok = False
    # 3. destination
    root = Path(cfg.destination.root)
    try:
        root.mkdir(parents=True, exist_ok=True)
        probe = root / ".sharecellar-probe"
        probe.write_text("x")
        probe.unlink()
        _p(
            f"[ok] archive folder writable: {root} ({human_size(shutil.disk_usage(root).free)} free)"
        )
    except OSError as exc:
        _p(f"[xx] archive folder not writable: {exc}")
        ok = False
    if not cfg.destination.unc_prefix:
        _p("[!!] destination.unc_prefix is empty: shortcuts cannot point to the NAS yet")
    _p("")
    _p(
        "Not verifiable without writing: the 'write' role on each site (needed to delete). In "
        "'dry-run' and 'copy' modes ShareCellar never writes to SharePoint."
    )
    return 0 if ok else 1


def cmd_sync(args: argparse.Namespace) -> int:
    svc = _service(args)
    libs = svc.sync_only(progress=_p)
    for lib in libs:
        n = svc.db.one(
            "SELECT count(*) c FROM items WHERE library_id=? AND is_folder=0", (lib.id,)
        )["c"]
        _p(f"{lib.site_url} / {lib.name}: {n} files in the inventory")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    svc = _service(args)
    _p("Read-only audit: nothing will be modified.")
    libs = svc.sync_only(progress=_p)
    data = audit_report.compute(
        svc.cfg, svc.db, libs, graph=svc.graph, probe_labels=args.probe_labels
    )
    out = Path(args.out or Path(svc.cfg.data_dir) / "reports")
    paths = audit_report.write_reports(data, out)
    _p(f"Scanned {data['totals']['files']} files ({human_size(data['totals']['bytes'])}).")
    for b in data["buckets"]:
        _p(
            f"  {b['label']:<22} {b['files']:>8} files  {human_size(b['bytes']):>10}  ~${b['monthly_saving_usd']}/month"
        )  # noqa: E501
    _p("Reports:")
    for p in paths:
        _p(f"  {p}")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    svc = _service(args)
    svc.sync_only(progress=_p)
    result, pid = svc.plan(svc.configured_libraries())
    _p(result.summary())
    shown = result.candidates if args.all else result.candidates[:50]
    for c in shown:
        _p(f"  {c.age_days:>5}d  {human_size(c.size):>9}  {c.library.name}/{c.path}   [{c.rule}]")
    if len(shown) < len(result.candidates):
        _p(f"  ... {len(result.candidates) - len(shown)} more (use --all)")
    _p(f"\nPlan id: {pid}")
    if svc.cfg.deletions_allowed:
        _p(f"To authorize SharePoint deletions for this plan:  sharecellar confirm-deletions {pid}")
    else:
        _p(f"Mode is {svc.cfg.effective_mode}: nothing can be deleted from SharePoint.")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    svc = _service(args)
    if args.mode:
        svc.cfg.defaults.mode = args.mode  # type: ignore[assignment]
        svc._graph = None
    if args.mode == "live" and not svc.cfg.safety.allow_deletions:
        _p("Refusing: live mode requires safety.allow_deletions: true in the configuration.")
        return 2
    if svc.cfg.effective_mode == "live" and not svc.deletions_confirmed:
        _p(
            "Live mode, but deletions are not confirmed yet: files will be copied and verified "
            "only. Run 'sharecellar plan' then 'sharecellar confirm-deletions <plan-id>'."
        )
    _p(f"Run in {svc.cfg.effective_mode.upper()} mode")
    run_id = svc.run_now("cli", progress=_p)
    if run_id is None:
        _p("Another run is already in progress.")
        return 1
    r = svc.db.one("SELECT * FROM runs WHERE id=?", (run_id,))
    _p(
        f"Run {run_id}: {r['status']} — candidates {r['candidates']}, archived {r['archived']}, "
        f"skipped {r['skipped']}, errors {r['errors']}" + (f" — {r['note']}" if r["note"] else "")
    )
    return 0 if r["status"] in {"ok", "stopped"} else 1


def cmd_confirm(args: argparse.Namespace) -> int:
    svc = _service(args)
    if not svc.cfg.deletions_allowed:
        _p("Refusing: needs mode 'live' and safety.allow_deletions: true.")
        return 2
    try:
        svc.confirm_deletions(args.plan_id, _operator())
    except ValueError as exc:
        _p(str(exc))
        return 1
    _p("Deletions authorized. Revoke any time with 'sharecellar revoke-deletions'.")
    return 0


def cmd_revoke(args: argparse.Namespace) -> int:
    _service(args).revoke_deletions()
    _p("Deletion authorization revoked.")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    svc = _service(args)
    row = find_catalog(svc.db, svc.cfg, args.ref)
    if not row:
        _p("Nothing in the catalog matches that reference.")
        return 1
    _p(f"Catalog #{row['id']}: {row['orig_path']} ({row['state']}, {human_size(row['size'] or 0)})")
    if svc.cfg.effective_mode != "live" or not svc.cfg.safety.allow_deletions:
        _p(
            "Dry run: restoring writes to SharePoint, which needs mode 'live'. "
            f"Archived copy: {Path(svc.cfg.destination.root) / (row['dest_rel_path'] or '')}"
        )
        return 0
    edited = row["nas_state"] == "modified"
    if edited:
        _p("This file was edited on the NAS: the edited version is what goes back to SharePoint.")
    try:
        res = restore(svc.cfg, svc.db, svc.graph, svc.audit, row["id"],
                      rename_on_conflict=args.rename, use_nas_version=edited)  # fmt: skip
    except RestoreError as exc:
        _p(f"Restore failed: {exc}")
        return 1
    _p(f"Restored to {res['path']} (hash verified).")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    svc = _service(args)
    cfg = svc.cfg
    _p(
        f"ShareCellar {__version__} — mode {cfg.effective_mode.upper()} — "
        f"deletions allowed: {cfg.deletions_allowed}, confirmed: {svc.deletions_confirmed}"
    )
    _p(
        f"Kill switch: {'ACTIVE' if os.path.exists(cfg.safety.kill_switch_file) else 'off'} "
        f"({cfg.safety.kill_switch_file})"
    )
    nxt = svc.next_run()
    _p(f"Schedule: {cfg.defaults.schedule}" + (f" (next {nxt:%Y-%m-%d %H:%M} UTC)" if nxt else ""))
    for r in svc.db.query(
        "SELECT state, count(*) n, coalesce(sum(size),0) b FROM catalog GROUP BY state"
    ):
        _p(f"  catalog {r['state']:<12} {r['n']:>7} files  {human_size(r['b'])}")
    for lib in svc.db.query("SELECT * FROM libraries"):
        q = (
            f"{human_size(lib['quota_used'] or 0)} / {human_size(lib['quota_total'] or 0)}"
            if lib["quota_total"]
            else "?"
        )  # noqa: E501
        _p(f"  library {lib['name']:<20} last sync {lib['last_sync'] or 'never'}  quota {q}")
    _p("Last runs:")
    for r in svc.db.query("SELECT * FROM runs ORDER BY id DESC LIMIT 5"):
        _p(
            f"  #{r['id']} {r['started_at']} {r['mode']:<8} {r['status']:<8} archived {r['archived']} "
            f"errors {r['errors']}" + (f" — {r['note']}" if r["note"] else "")
        )
    errs = svc.db.query("SELECT orig_path, error, attempts FROM catalog WHERE error IS NOT NULL "
                        "AND state IN ('failed','detected','downloading','verified','stored') LIMIT 10")  # fmt: skip
    if errs:
        _p("Open errors:")
        for e in errs:
            _p(f"  {e['orig_path']}: {e['error']} (attempt {e['attempts']})")
    return 0


def cmd_audit_verify(args: argparse.Namespace) -> int:
    svc = _service(args)
    ok, n, msg = svc.audit.verify()
    _p(f"{msg} ({n} entries)")
    return 0 if ok else 1


def cmd_stop(args: argparse.Namespace) -> int:
    svc = _service(args)
    p = Path(svc.cfg.safety.kill_switch_file)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("stopped from the CLI\n")
    _p(f"Kill switch set ({p}). Remove it with 'sharecellar resume'.")
    return 0


def cmd_resume(args: argparse.Namespace) -> int:
    Path(_service(args).cfg.safety.kill_switch_file).unlink(missing_ok=True)
    _p("Kill switch cleared.")
    return 0


def cmd_user(args: argparse.Namespace) -> int:
    from .util import iso, utcnow
    from .web.security import hash_password

    svc = _service(args)
    if args.action == "list":
        for r in svc.db.query("SELECT username, role, last_login FROM users ORDER BY username"):
            _p(f"{r['username']}  ({r['role']})  last login: {r['last_login'] or 'never'}")
        return 0
    if args.action == "delete":
        _p(
            f"{svc.db.execute('DELETE FROM users WHERE username=?', (args.username,))} user(s) deleted"
        )
        return 0
    pw = os.environ.get("SHARECELLAR_NEW_PASSWORD") or getpass.getpass("Password (12+ chars): ")
    if not os.environ.get("SHARECELLAR_NEW_PASSWORD") and getpass.getpass("Repeat: ") != pw:
        _p("Passwords differ.")
        return 1
    try:
        h = hash_password(pw)
    except ValueError as exc:
        _p(str(exc))
        return 1
    svc.db.execute(
        "INSERT INTO users(username, pw_hash, role, created_at) VALUES (?,?,'admin',?) "
        "ON CONFLICT(username) DO UPDATE SET pw_hash=excluded.pw_hash",
        (args.username, h, iso(utcnow())),
    )
    _p(f"User {args.username} saved.")
    return 0


def cmd_testdata(args: argparse.Namespace) -> int:
    """Generate test files on a TEST site. Writes to SharePoint: guarded three ways."""
    from . import testdata
    from .graph.auth import TokenProvider
    from .graph.client import GraphClient

    cfg = load_config(args.config)
    found = cfg.find_library(args.site, args.library)
    if not found:
        _p("Refusing: that site/library is not in the configuration file.")
        return 2
    if not args.yes_write:
        _p("This uploads test files to SharePoint. Re-run with --yes-write on a TEST site only.")
        return 2
    graph = GraphClient(cfg.graph_base_url, TokenProvider(cfg).token, read_only=False)
    info = graph.resolve_site(args.site)
    drive = next(
        (d for d in graph.list_drives(info["id"]) if d["name"].lower() == args.library.lower()),
        None,
    )
    if not drive:
        _p("Library not found.")
        return 1
    _p(
        f"Writing test data to '{info['name']}' / '{drive['name']}' under folder {testdata.ROOT_FOLDER}/"
    )
    n = testdata.generate(graph, drive["id"], testdata.default_specs(args.big_mb), progress=_p,
                          checkout=graph.checkout_item)  # fmt: skip
    _p(
        f"{n} file(s) created. Delete the folder '{testdata.ROOT_FOLDER}' in SharePoint to clean up."
    )
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .web.app import create_app

    svc = _service(args)
    cfg = svc.cfg
    if not cfg.sites:
        _p("Warning: no site configured; the UI will be empty.")
    svc.start_background()
    forced = (
        " (forced by SHARECELLAR_FORCE_DRY_RUN)"
        if os.environ.get("SHARECELLAR_FORCE_DRY_RUN")
        else ""
    )
    svc.audit.event(
        "service_started",
        f"version {__version__}, mode {cfg.effective_mode}{forced}, deletions_allowed={cfg.deletions_allowed}, "
        f"schedule '{cfg.defaults.schedule}'",
        mode=cfg.effective_mode,
    )
    _p(
        f"ShareCellar {__version__} — mode {cfg.effective_mode.upper()} — schedule '{cfg.defaults.schedule}'"
    )
    if not cfg.web.enabled:
        import time

        while True:
            time.sleep(3600)
    uvicorn.run(create_app(svc), host=cfg.web.host, port=cfg.web.port, log_level="info",
                proxy_headers=False)  # fmt: skip
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    """Run the web UI against an in-memory fake SharePoint. No tenant, no network, no secrets."""
    import tempfile

    import uvicorn

    from .testing.demo import build_demo
    from .web.app import create_app

    base = Path(args.dir) if args.dir else Path(tempfile.mkdtemp(prefix="sharecellar-demo-"))
    svc, password = build_demo(base, mode=args.mode)
    app = create_app(svc)
    _p(f"Demo folder: {base}")
    _p(f"Open http://127.0.0.1:{args.port}   user: demo   password: {password}")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


# ---------------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sharecellar", description="Archive old SharePoint files to a NAS."
    )
    p.add_argument("--version", action="version", version=f"sharecellar {__version__}")
    p.add_argument("-c", "--config", default=DEFAULT_CONFIG, help="path to config.yaml")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("auth-check", help="verify tenant, app, permissions and sites").set_defaults(
        fn=cmd_auth_check
    )  # noqa: E501
    sub.add_parser("sync", help="refresh the local inventory (read-only)").set_defaults(fn=cmd_sync)
    a = sub.add_parser("audit", help="read-only report: how much could be archived")
    a.add_argument("--out", help="output folder (default: <data_dir>/reports)")
    a.add_argument(
        "--probe-labels",
        type=int,
        default=0,
        metavar="N",
        help="sample N old files for Purview labels",
    )  # noqa: E501
    a.set_defaults(fn=cmd_audit)
    pl = sub.add_parser("plan", help="dry-run: list what would be archived")
    pl.add_argument("--all", action="store_true")
    pl.set_defaults(fn=cmd_plan)
    r = sub.add_parser("run", help="archive according to the configured mode")
    r.add_argument(
        "--mode", choices=["dry-run", "copy", "live"], help="override the configured mode"
    )
    r.set_defaults(fn=cmd_run)
    c = sub.add_parser(
        "confirm-deletions", help="authorize SharePoint deletions after reviewing a plan"
    )
    c.add_argument("plan_id")
    c.set_defaults(fn=cmd_confirm)
    sub.add_parser("revoke-deletions", help="withdraw the authorization").set_defaults(
        fn=cmd_revoke
    )
    rs = sub.add_parser("restore", help="put an archived file back in SharePoint")
    rs.add_argument("ref", help="catalog id, stub file, archived path or '<library>/<path>'")
    rs.add_argument("--rename", action="store_true", help="restore as a copy if the name is taken")
    rs.set_defaults(fn=cmd_restore)
    sub.add_parser("status", help="state, last runs, quotas, errors").set_defaults(fn=cmd_status)
    sub.add_parser("audit-verify", help="check the integrity of the audit journal").set_defaults(
        fn=cmd_audit_verify
    )  # noqa: E501
    sub.add_parser("stop", help="set the kill switch").set_defaults(fn=cmd_stop)
    sub.add_parser("resume", help="clear the kill switch").set_defaults(fn=cmd_resume)
    u = sub.add_parser("user", help="manage web UI users")
    u.add_argument("action", choices=["add", "passwd", "list", "delete"])
    u.add_argument("username", nargs="?", default="")
    u.set_defaults(fn=cmd_user)
    td = sub.add_parser("testdata", help="upload generated test files to a TEST site (writes!)")
    td.add_argument("--site", required=True)
    td.add_argument("--library", required=True)
    td.add_argument("--big-mb", type=int, default=0, help="also upload one large file of N MB")
    td.add_argument(
        "--yes-write", action="store_true", help="acknowledge that this writes to SharePoint"
    )
    td.set_defaults(fn=cmd_testdata)
    sub.add_parser(
        "serve", help="service mode: scheduler + web UI (container default)"
    ).set_defaults(fn=cmd_serve)
    d = sub.add_parser("demo", help="try the web UI on fake data (no tenant needed)")
    d.add_argument("--port", type=int, default=8080)
    d.add_argument("--dir")
    d.add_argument("--mode", choices=["dry-run", "copy", "live"], default="live")
    d.set_defaults(fn=cmd_demo)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")  # fmt: skip
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if args.cmd in {"user"} and args.action in {"add", "passwd", "delete"} and not args.username:
        _p("A username is required.")
        return 2
    try:
        return int(args.fn(args))
    except ConfigError as exc:
        _p(str(exc))
        return 2
    except GraphError as exc:
        _p(f"Microsoft Graph error: {exc}")
        return 1
    except KeyboardInterrupt:
        _p("Interrupted. State is saved; run again to resume.")
        return 130


_ = (AppConfig, planner)  # public re-exports for scripting

if __name__ == "__main__":
    sys.exit(main())
