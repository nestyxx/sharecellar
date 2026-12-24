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
    return Service(cfg, config_path=args.config)


def _operator() -> str:
    """Who is at the keyboard. In a container the uid often has no passwd entry (getuser fails)."""
    try:
        return getpass.getuser()
    except (KeyError, OSError):
        return f"uid:{os.getuid()}" if hasattr(os, "getuid") else "cli"


def _p(msg: str = "") -> None:
    try:
        print(msg, flush=True)
    except (
        UnicodeEncodeError
    ):  # console Windows en cp1252 : ne jamais planter sur un nom de fichier
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        print(msg.encode(enc, "replace").decode(enc), flush=True)


# ------------------------------------------------------------------ commands
def cmd_auth_check(args: argparse.Namespace) -> int:
    svc = _service(args)
    cfg = svc.cfg
    ok = True
    _p(f"ShareCellar {__version__} — mode : {cfg.effective_mode.upper()}")
    # 1. token
    try:
        from .graph.auth import TokenProvider

        token = TokenProvider(cfg).token()
        claims = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "=="))
        roles = claims.get("roles", [])
        _p(
            f"[ok] jeton obtenu pour le tenant {claims.get('tid')} (application {claims.get('appid') or claims.get('azp')})"
        )
        _p(f"     rôles de l'application : {', '.join(roles) or 'aucun'}")
        if "Sites.Selected" not in roles and not {"Sites.Read.All", "Sites.ReadWrite.All"} & set(
            roles
        ):  # noqa: E501
            _p(
                "[!!] ni Sites.Selected ni Sites.*.All n'est accordé (consentement administrateur manquant ?)"
            )
            ok = False
        if {"Sites.Read.All", "Sites.ReadWrite.All", "Sites.FullControl.All"} & set(roles):
            _p(
                "[!!] permission large Sites.*.All détectée : préférez Sites.Selected (moindre privilège)"
            )
    except Exception as exc:  # noqa: BLE001
        _p(f"[xx] échec de l'authentification : {type(exc).__name__}: {exc}")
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
                        f"[xx]   bibliothèque '{lib.name}' introuvable (disponibles : {', '.join(x['name'] for x in drives.values())})"
                    )  # noqa: E501
                    ok = False
                    continue
                root = graph.get_item(d["id"], "root")
                q = graph.drive_quota(d["id"])
                _p(
                    f"[ok]   bibliothèque '{lib.name}' : lisible ; quota utilisé {human_size(q.get('used', 0))}"
                    f" sur {human_size(q.get('total', 0))}"
                    if root
                    else f"[xx]   lecture impossible de '{lib.name}'"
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
            f"[ok] dossier d'archive accessible en écriture : {root} ({human_size(shutil.disk_usage(root).free)} libres)"
        )
    except OSError as exc:
        _p(f"[xx] dossier d'archive inaccessible en écriture : {exc}")
        ok = False
    if not cfg.destination.unc_prefix:
        _p(
            "[!!] destination.unc_prefix est vide : les raccourcis ne peuvent pas encore pointer vers le NAS"
        )
    _p("")
    _p(
        "Non vérifiable sans écrire : le rôle « write » sur chaque site (nécessaire pour supprimer). En "
        "mode « dry-run » ou « copy », ShareCellar n'écrit jamais dans SharePoint."
    )
    return 0 if ok else 1


def cmd_sync(args: argparse.Namespace) -> int:
    svc = _service(args)
    libs = svc.sync_only(progress=_p)
    for lib in libs:
        n = svc.db.one(
            "SELECT count(*) c FROM items WHERE library_id=? AND is_folder=0", (lib.id,)
        )["c"]
        _p(f"{lib.site_url} / {lib.name}: {n} fichiers dans l'inventaire")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    svc = _service(args)
    _p("Audit en lecture seule : rien ne sera modifié.")
    libs = svc.sync_only(progress=_p)
    data = audit_report.compute(
        svc.cfg, svc.db, libs, graph=svc.graph, probe_labels=args.probe_labels
    )
    out = Path(args.out or Path(svc.cfg.data_dir) / "reports")
    paths = audit_report.write_reports(data, out)
    _p(f"Analysé : {data['totals']['files']} fichiers ({human_size(data['totals']['bytes'])}).")
    for b in data["buckets"]:
        _p(
            f"  {b['label']:<22} {b['files']:>8} fichiers  {human_size(b['bytes']):>10}  ~{b['monthly_saving_usd']} $/mois"
        )  # noqa: E501
    _p("Reports:")
    for p in paths:
        _p(f"  {p}")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    svc = _service(args)
    svc.sync_only(progress=_p)
    result, pid = svc.plan()
    _p(result.summary())
    shown = result.candidates if args.all else result.candidates[:50]
    for c in shown:
        _p(f"  {c.age_days:>5}d  {human_size(c.size):>9}  {c.library.name}/{c.path}   [{c.rule}]")
    if len(shown) < len(result.candidates):
        _p(f"  ... {len(result.candidates) - len(shown)} de plus (utilisez --all)")
    _p(f"\nPlan n° {pid}")
    if svc.cfg.deletions_allowed:
        _p(
            f"Pour autoriser les suppressions SharePoint de ce plan :  sharecellar confirm-deletions {pid}"
        )
    else:
        _p(f"Le mode est {svc.cfg.effective_mode} : rien ne peut être supprimé de SharePoint.")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    svc = _service(args)
    if args.mode:
        svc.cfg.defaults.mode = args.mode  # type: ignore[assignment]
        svc._graph = None
    if args.mode == "live" and not svc.cfg.safety.allow_deletions:
        _p("Refusé : le mode live exige safety.allow_deletions: true dans la configuration.")
        return 2
    if svc.cfg.effective_mode == "live" and not svc.deletions_confirmed:
        _p(
            "Mode live, mais les suppressions ne sont pas (toutes) autorisées : les fichiers concernés sont "
            "seulement copiés et vérifiés. Lancez « sharecellar plan » puis « sharecellar confirm-deletions <n° de plan> »."
        )
    _p(f"Passage en mode {svc.cfg.effective_mode.upper()}")
    run_id = svc.run_now("cli", progress=_p)
    if run_id is None:
        _p("Un passage est déjà en cours.")
        return 1
    r = svc.db.one("SELECT * FROM runs WHERE id=?", (run_id,))
    _p(
        f"Passage {run_id} : {r['status']} — candidats {r['candidates']}, archivés {r['archived']}, "
        f"ignorés {r['skipped']}, erreurs {r['errors']}" + (f" — {r['note']}" if r["note"] else "")
    )
    return 0 if r["status"] in {"ok", "stopped"} else 1


def cmd_confirm(args: argparse.Namespace) -> int:
    svc = _service(args)
    if not svc.cfg.deletions_allowed:
        _p("Refusé : il faut le mode « live » et safety.allow_deletions: true.")
        return 2
    try:
        svc.confirm_deletions(args.plan_id, _operator())
    except ValueError as exc:
        _p(str(exc))
        return 1
    _p(
        "Suppressions autorisées. Retirez l'autorisation à tout moment avec « sharecellar revoke-deletions »."
    )
    return 0


def cmd_revoke(args: argparse.Namespace) -> int:
    _service(args).revoke_deletions()
    _p("Autorisation de suppression retirée.")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    svc = _service(args)
    row = find_catalog(svc.db, svc.cfg, args.ref)
    if not row:
        _p("Rien dans le catalogue ne correspond à cette référence.")
        return 1
    _p(
        f"Catalogue n° {row['id']} : {row['orig_path']} ({row['state']}, {human_size(row['size'] or 0)})"
    )
    if svc.cfg.effective_mode != "live" or not svc.cfg.safety.allow_deletions:
        _p(
            "Simulation : restaurer écrit dans SharePoint, ce qui demande le mode « live ». "
            f"Copie archivée : {Path(svc.cfg.destination.root) / (row['dest_rel_path'] or '')}"
        )
        return 0
    edited = row["nas_state"] == "modified"
    if edited:
        _p(
            "Ce fichier a été modifié sur le NAS : c'est la version modifiée qui retourne dans SharePoint."
        )
    try:
        res = restore(svc.cfg, svc.db, svc.graph, svc.audit, row["id"],
                      rename_on_conflict=args.rename, use_nas_version=edited)  # fmt: skip
    except RestoreError as exc:
        _p(f"Échec de la restauration : {exc}")
        return 1
    folder = res["path"].rpartition("/")[0]
    _p(f"Restauré : {folder + '/' if folder else ''}{res['name']} (empreinte vérifiée).")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    svc = _service(args)
    cfg = svc.cfg
    _p(
        f"ShareCellar {__version__} — mode {cfg.effective_mode.upper()} — "
        f"suppressions autorisées : {cfg.deletions_allowed}, confirmées : {svc.deletions_confirmed}"
    )
    _p(
        f"Arrêt d'urgence : {'ACTIF' if os.path.exists(cfg.safety.kill_switch_file) else 'inactif'} "
        f"({cfg.safety.kill_switch_file})"
    )
    nxt = svc.next_run()
    _p(
        f"Planification : {cfg.defaults.schedule}"
        + (f" (prochain {nxt:%Y-%m-%d %H:%M %Z})" if nxt else "")
    )
    for r in svc.db.query(
        "SELECT state, count(*) n, coalesce(sum(size),0) b FROM catalog GROUP BY state"
    ):
        _p(f"  catalog {r['state']:<12} {r['n']:>7} fichiers  {human_size(r['b'])}")
    for lib in svc.db.query("SELECT * FROM libraries"):
        q = (
            f"{human_size(lib['quota_used'] or 0)} / {human_size(lib['quota_total'] or 0)}"
            if lib["quota_total"]
            else "?"
        )  # noqa: E501
        _p(
            f"  bibliothèque {lib['name']:<20} dernière synchro {lib['last_sync'] or 'jamais'}  quota {q}"
        )
    _p("Derniers passages :")
    for r in svc.db.query("SELECT * FROM runs ORDER BY id DESC LIMIT 5"):
        _p(
            f"  #{r['id']} {r['started_at']} {r['mode']:<8} {r['status']:<8} archivés {r['archived']} "
            f"erreurs {r['errors']}" + (f" — {r['note']}" if r["note"] else "")
        )
    errs = svc.db.query("SELECT orig_path, error, attempts FROM catalog WHERE error IS NOT NULL "
                        "AND state IN ('failed','detected','downloading','verified','stored') LIMIT 10")  # fmt: skip
    if errs:
        _p("Erreurs ouvertes :")
        for e in errs:
            _p(f"  {e['orig_path']}: {e['error']} (tentative {e['attempts']})")
    return 0


def cmd_audit_verify(args: argparse.Namespace) -> int:
    svc = _service(args)
    ok, n, msg = svc.audit.verify()
    _p(f"{msg} ({n} entrées)")
    return 0 if ok else 1


def cmd_stop(args: argparse.Namespace) -> int:
    svc = _service(args)
    p = Path(svc.cfg.safety.kill_switch_file)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("arrêt demandé en ligne de commande\n")
    _p(f"Arrêt d'urgence activé ({p}). Levez-le avec « sharecellar resume ».")
    return 0


def cmd_resume(args: argparse.Namespace) -> int:
    Path(_service(args).cfg.safety.kill_switch_file).unlink(missing_ok=True)
    _p("Arrêt d'urgence levé.")
    return 0


def cmd_user(args: argparse.Namespace) -> int:
    from .util import iso, utcnow
    from .web.security import hash_password

    svc = _service(args)
    if args.action == "list":
        for r in svc.db.query("SELECT username, role, last_login FROM users ORDER BY username"):
            _p(
                f"{r['username']}  ({r['role']})  dernière connexion : {r['last_login'] or 'jamais'}"
            )
        return 0
    if args.action == "delete":
        _p(
            f"{svc.db.execute('DELETE FROM users WHERE username=?', (args.username,))} utilisateur(s) supprimé(s)"
        )
        return 0
    pw = os.environ.get("SHARECELLAR_NEW_PASSWORD") or getpass.getpass(
        "Mot de passe (12 caractères minimum) : "
    )
    if not os.environ.get("SHARECELLAR_NEW_PASSWORD") and getpass.getpass("Répétez : ") != pw:
        _p("Les mots de passe diffèrent.")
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
    _p(f"Utilisateur {args.username} enregistré.")
    return 0


def cmd_testdata(args: argparse.Namespace) -> int:
    """Generate test files on a TEST site. Writes to SharePoint: guarded three ways."""
    from . import testdata
    from .graph.auth import TokenProvider
    from .graph.client import GraphClient

    cfg = load_config(args.config)
    found = cfg.find_library(args.site, args.library)
    if not found:
        _p("Refusé : ce site ou cette bibliothèque n'est pas dans le fichier de configuration.")
        return 2
    if not args.yes_write:
        _p(
            "Ceci envoie des fichiers de test dans SharePoint. Relancez avec --yes-write, sur un site de TEST uniquement."
        )
        return 2
    graph = GraphClient(cfg.graph_base_url, TokenProvider(cfg).token, read_only=False)
    info = graph.resolve_site(args.site)
    drive = next(
        (d for d in graph.list_drives(info["id"]) if d["name"].lower() == args.library.lower()),
        None,
    )
    if not drive:
        _p("Bibliothèque introuvable.")
        return 1
    _p(
        f"Écriture des données de test dans '{info['name']}' / '{drive['name']}', dossier {testdata.ROOT_FOLDER}/"
    )
    n = testdata.generate(graph, drive["id"], testdata.default_specs(args.big_mb), progress=_p,
                          checkout=graph.checkout_item)  # fmt: skip
    _p(
        f"{n} fichier(s) créé(s). Supprimez le dossier '{testdata.ROOT_FOLDER}' dans SharePoint pour nettoyer."
    )
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from .web.app import create_app

    svc = _service(args)
    cfg = svc.cfg
    if not cfg.sites:
        _p("Attention : aucun site configuré, l'interface sera vide.")
    svc.start_background()
    forced = (
        " (imposé par SHARECELLAR_FORCE_DRY_RUN)"
        if os.environ.get("SHARECELLAR_FORCE_DRY_RUN")
        else ""
    )
    svc.audit.event(
        "service_started",
        f"version {__version__}, mode {cfg.effective_mode}{forced}, suppressions autorisées : {cfg.deletions_allowed}, "
        f"planification '{cfg.defaults.schedule}'",
        mode=cfg.effective_mode,
    )
    _p(
        f"ShareCellar {__version__} — mode {cfg.effective_mode.upper()} — planification '{cfg.defaults.schedule}'"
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
    _p(f"Dossier de démonstration : {base}")
    _p(f"Ouvrez http://127.0.0.1:{args.port}   utilisateur : demo   mot de passe : {password}")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


# ---------------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sharecellar", description="Archive les anciens fichiers SharePoint sur un NAS."
    )
    p.add_argument("--version", action="version", version=f"sharecellar {__version__}")
    p.add_argument("-c", "--config", default=DEFAULT_CONFIG, help="chemin de config.yaml")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser(
        "auth-check", help="vérifie le tenant, l'application, les permissions et les sites"
    ).set_defaults(fn=cmd_auth_check)  # noqa: E501
    sub.add_parser("sync", help="actualise l'inventaire local (lecture seule)").set_defaults(
        fn=cmd_sync
    )
    a = sub.add_parser("audit", help="rapport en lecture seule : ce qui pourrait être archivé")
    a.add_argument("--out", help="dossier de sortie (par défaut : <data_dir>/reports)")
    a.add_argument(
        "--probe-labels",
        type=int,
        default=0,
        metavar="N",
        help="échantillonne N anciens fichiers pour lire les étiquettes Purview",
    )  # noqa: E501
    a.set_defaults(fn=cmd_audit)
    pl = sub.add_parser("plan", help="simulation : liste ce qui serait archivé")
    pl.add_argument("--all", action="store_true")
    pl.set_defaults(fn=cmd_plan)
    r = sub.add_parser("run", help="archive selon le mode configuré")
    r.add_argument("--mode", choices=["dry-run", "copy", "live"], help="remplace le mode configuré")
    r.set_defaults(fn=cmd_run)
    c = sub.add_parser(
        "confirm-deletions", help="autorise les suppressions SharePoint après relecture d'un plan"
    )
    c.add_argument("plan_id")
    c.set_defaults(fn=cmd_confirm)
    sub.add_parser("revoke-deletions", help="retire l'autorisation").set_defaults(fn=cmd_revoke)
    rs = sub.add_parser("restore", help="remet un fichier archivé dans SharePoint")
    rs.add_argument(
        "ref", help="n° de catalogue, raccourci, chemin archivé ou '<bibliothèque>/<chemin>'"
    )
    rs.add_argument(
        "--rename", action="store_true", help="restaure sous forme de copie si le nom est pris"
    )
    rs.set_defaults(fn=cmd_restore)
    sub.add_parser("status", help="état, derniers passages, quotas, erreurs").set_defaults(
        fn=cmd_status
    )
    sub.add_parser("audit-verify", help="vérifie l'intégrité du journal d'audit").set_defaults(
        fn=cmd_audit_verify
    )  # noqa: E501
    sub.add_parser("stop", help="active l'arrêt d'urgence").set_defaults(fn=cmd_stop)
    sub.add_parser("resume", help="lève l'arrêt d'urgence").set_defaults(fn=cmd_resume)
    u = sub.add_parser("user", help="gère les utilisateurs de l'interface web")
    u.add_argument("action", choices=["add", "passwd", "list", "delete"])
    u.add_argument("username", nargs="?", default="")
    u.set_defaults(fn=cmd_user)
    td = sub.add_parser(
        "testdata", help="envoie des fichiers de test générés sur un site de TEST (écrit !)"
    )
    td.add_argument("--site", required=True)
    td.add_argument("--library", required=True)
    td.add_argument("--big-mb", type=int, default=0, help="envoie aussi un gros fichier de N Mo")
    td.add_argument(
        "--yes-write", action="store_true", help="confirme que cela écrit dans SharePoint"
    )
    td.set_defaults(fn=cmd_testdata)
    sub.add_parser(
        "serve", help="mode service : planificateur + interface web (par défaut dans le conteneur)"
    ).set_defaults(fn=cmd_serve)
    d = sub.add_parser(
        "demo", help="essaie l'interface web sur des données factices (aucun tenant requis)"
    )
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
        _p("Un identifiant est obligatoire.")
        return 2
    try:
        return int(args.fn(args))
    except ConfigError as exc:
        _p(str(exc))
        return 2
    except GraphError as exc:
        _p(f"Erreur Microsoft Graph : {exc}")
        return 1
    except KeyboardInterrupt:
        _p("Interrompu. L'état est enregistré : relancez pour reprendre.")
        return 130


_ = (AppConfig, planner)  # public re-exports for scripting

if __name__ == "__main__":
    sys.exit(main())
