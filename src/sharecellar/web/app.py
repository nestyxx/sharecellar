"""REST API + static single-page UI. The engine knows nothing about this module."""

from __future__ import annotations

import logging
import os
import secrets
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import yaml
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .. import __version__, incidents
from ..alerts import send_errors
from ..engine import approval, planner
from ..service import Service
from ..util import Retention, human_size, iso, parse_iso, utcnow
from .identity_api import register as register_identity
from .notify_api import register as register_alerts
from .security import (
    MIN_PASSWORD_LEN,
    LoginThrottle,
    SessionSigner,
    hash_password,
    network_allowed,
    verify_password,
)
from .settings_api import register as register_settings
from .views import Views

log = logging.getLogger("sharecellar.web")
STATIC = Path(__file__).parent / "static"
COOKIE = "sc_session"
MUTATING = {"POST", "PUT", "PATCH", "DELETE"}


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class SetupBody(Credentials):
    token: str


class RuleBody(BaseModel):
    library_id: int
    path: str = Field(max_length=2000)
    kind: str = Field(pattern="^(never|always|retention)$")
    value: str | None = None
    note: str | None = Field(default=None, max_length=300)


class SelectionBody(BaseModel):
    library_id: int
    path: str = Field(max_length=2000)  # "" = the whole library
    archive: bool


class ArchiveBody(BaseModel):
    library_id: int
    item_ids: list[str] = Field(min_length=1, max_length=500)


class FolderRestoreBody(BaseModel):
    library_id: int
    path: str = Field(max_length=2000)
    confirm: bool = False


class ConfirmBody(BaseModel):
    plan_id: str
    password: str


class KillBody(BaseModel):
    on: bool


STATIC_TYPES = {".js", ".css", ".svg", ".woff2", ".html", ".png", ".ico"}


def create_app(svc: Service) -> FastAPI:
    cfg = svc.cfg
    views = Views(svc)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        stop = threading.Event()
        threading.Thread(target=views.keep_warm, args=(stop,), name="views", daemon=True).start()
        yield
        stop.set()

    app = FastAPI(title="ShareCellar", version=__version__, docs_url=None, redoc_url=None,
                  lifespan=lifespan,
                  openapi_url="/api/openapi.json" if os.environ.get("SHARECELLAR_DEBUG") else None)  # fmt: skip
    signer = SessionSigner(cfg.data_dir)
    throttle = LoginThrottle()
    setup_token: dict[str, str | None] = {"value": None}
    if not svc.db.one("SELECT 1 FROM users LIMIT 1"):
        setup_token["value"] = secrets.token_urlsafe(18)
        log.warning("Aucun compte : jeton de première configuration (valable jusqu'au redémarrage) : %s",
                    setup_token["value"])  # fmt: skip
        print(
            f"\n  ShareCellar, jeton de première configuration : {setup_token['value']}\n",
            flush=True,
        )

    # ------------------------------------------------------------ middleware
    @app.middleware("http")
    async def guard(request: Request, call_next):  # type: ignore[no-untyped-def]
        ip = request.client.host if request.client else None
        if not network_allowed(ip, cfg.web.allowed_networks):
            return PlainTextResponse(
                "Interdit : cette interface n'est accessible que depuis le réseau local.", 403
            )
        resp: Response = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        if request.url.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    # ------------------------------------------------------------- auth deps
    def session(request: Request) -> dict[str, Any]:
        data = signer.read(request.cookies.get(COOKIE))
        if not data:
            raise HTTPException(401, "authentification requise")
        if request.method in MUTATING and not secrets.compare_digest(
            request.headers.get("x-csrf-token", ""), data.get("csrf", "")
        ):
            raise HTTPException(403, "jeton CSRF absent ou invalide")
        return data

    def set_cookie(resp: Response, username: str) -> str:
        value, csrf = signer.issue(username, cfg.web.session_hours)
        resp.set_cookie(COOKIE, value, max_age=cfg.web.session_hours * 3600, httponly=True,
                        samesite="strict", secure=cfg.web.secure_cookies, path="/")  # fmt: skip
        return csrf

    # ----------------------------------------------------------------- public
    @app.get("/api/session")
    def get_session(request: Request) -> dict[str, Any]:
        data = signer.read(request.cookies.get(COOKIE))
        return {
            "authenticated": bool(data), "user": data["u"] if data else None,
            "csrf": data["csrf"] if data else None,
            "setup_required": setup_token["value"] is not None,
            "version": __version__, "mode": cfg.effective_mode,
            "configured": cfg.configured if data else None,
        }  # fmt: skip

    @app.post("/api/setup")
    def setup(body: SetupBody, response: Response) -> dict[str, Any]:
        tok = setup_token["value"]
        if tok is None or not secrets.compare_digest(body.token, tok):
            raise HTTPException(
                403, "jeton de configuration invalide (voir le journal du conteneur)"
            )
        try:
            pw = hash_password(body.password)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        svc.db.execute("INSERT INTO users(username, pw_hash, role, created_at) VALUES (?,?,?,?)",
                       (body.username.strip(), pw, "admin", iso(utcnow())))  # fmt: skip
        setup_token["value"] = None
        csrf = set_cookie(response, body.username.strip())
        svc.audit.event(
            "user_created",
            "premier administrateur (configuration initiale)",
            actor=body.username.strip(),
        )
        return {"ok": True, "csrf": csrf}

    @app.post("/api/login")
    def login(body: Credentials, request: Request, response: Response) -> dict[str, Any]:
        ip = request.client.host if request.client else "?"
        wait = throttle.blocked_for(ip, body.username)
        if wait:
            raise HTTPException(429, f"trop de tentatives, réessayez dans {wait} s")
        row = svc.db.one("SELECT * FROM users WHERE username=? COLLATE NOCASE", (body.username,))
        # verify against a dummy hash too, so timing does not reveal valid usernames
        stored = row["pw_hash"] if row else "scrypt$32768$8$1$AAAAAAAAAAAAAAAAAAAAAA$AAAA"
        if not (verify_password(body.password, stored) and row):
            throttle.fail(ip, body.username)
            svc.audit.event("login_failed", f"utilisateur={body.username[:40]!r} depuis {ip}")
            raise HTTPException(401, "identifiant ou mot de passe incorrect")
        throttle.ok(ip, body.username)
        svc.db.execute("UPDATE users SET last_login=? WHERE username=?", (iso(utcnow()), row["username"]))  # fmt: skip
        svc.audit.event("login", f"depuis {ip}", actor=row["username"])
        return {"ok": True, "csrf": set_cookie(response, row["username"])}

    @app.post("/api/logout")
    def logout(response: Response) -> dict[str, bool]:
        response.delete_cookie(COOKIE, path="/")
        return {"ok": True}

    # ---------------------------------------------------------------- overview
    def chosen_in(library_id: int, lib_cfg: Any) -> dict[str, Any]:
        """The choices of a library, as people wrote them: what is in, what is left out."""
        rules = planner.RuleSet.load(svc.db, library_id, lib_cfg)
        return {
            "all": rules.selected(""),
            "on": sorted(p for k, p in rules.always.items() if k and k not in rules.never),
            "off": sorted(p for k, p in rules.never.items() if k),
        }

    @app.get("/api/overview")
    def overview(_: dict = Depends(session)) -> dict[str, Any]:
        states = {r["state"]: r for r in svc.db.query(
            "SELECT state, count(*) n, coalesce(sum(size),0) b FROM catalog GROUP BY state")}  # fmt: skip
        libs = []
        for r in svc.db.query("SELECT * FROM libraries ORDER BY id"):
            found = cfg.find_library(r["site_url"], r["name"])
            site_cfg, lib_cfg = found if found else (None, None)
            arch = svc.db.one("SELECT count(*) n, coalesce(sum(size),0) b FROM catalog WHERE library_id=? AND state='archived'", (r["id"],))  # fmt: skip
            libs.append({"id": r["id"], "site": r["site_url"], "name": r["name"],
                         "site_label": (site_cfg.label if site_cfg and site_cfg.label else r["site_url"].rstrip("/").rsplit("/", 1)[-1]),
                         "enabled": bool(site_cfg and site_cfg.enabled), "configured": found is not None,
                         "path": "/" + "/".join(cfg.archive_parts(site_cfg, lib_cfg)) if found else None,
                         "retention": (lib_cfg.retention or site_cfg.retention or cfg.defaults.retention) if found else None,
                         "choice": chosen_in(r["id"], lib_cfg) if found else None,
                         "archived_files": arch["n"], "archived_bytes": arch["b"],
                         "last_sync": r["last_sync"], "quota_used": r["quota_used"],
                         "quota_total": r["quota_total"],
                         "files": svc.db.one("SELECT count(*) c FROM items WHERE library_id=? AND is_folder=0 AND is_root=0", (r["id"],))["c"]})  # fmt: skip
        archived = states.get("archived")
        gb = (archived["b"] if archived else 0) / 1024**3
        nxt = svc.next_run()
        return {
            "mode": cfg.effective_mode,
            "deletions_allowed": cfg.deletions_allowed,
            "deletions_confirmed": svc.deletions_confirmed,
            "kill_switch": os.path.exists(cfg.safety.kill_switch_file),
            "running": svc.run_lock.locked(),
            "schedule": cfg.defaults.schedule, "next_run": iso(nxt) if nxt else None,
            "retention_default": cfg.defaults.retention,
            "libraries": libs, "unc_prefix": cfg.destination.unc_prefix, "sites_configured": len(cfg.sites),
            "states": {k: {"files": v["n"], "bytes": v["b"]} for k, v in states.items()},
            "freed_bytes": archived["b"] if archived else 0,
            "monthly_saving_usd": round(gb * 0.20, 2),
            "last_failure": incidents.last_failure(svc.db),
            "certificate": incidents.certificate_status(cfg),
            "notify_errors": send_errors(svc.db),
            "runs": [dict(r) for r in svc.db.query("SELECT * FROM runs ORDER BY id DESC LIMIT 8")],
            "jobs": [dict(r) for r in svc.db.query("SELECT * FROM jobs ORDER BY id DESC LIMIT 8")],
            "failed": svc.db.one("SELECT count(*) c FROM catalog WHERE state='failed'")["c"],
            "nas_edits": {
                "mode": cfg.nas_edits.mode, "settle_minutes": cfg.nas_edits.settle_minutes,
                "modified": svc.db.one("SELECT count(*) c FROM catalog WHERE state='archived' AND nas_state='modified'")["c"],
                "missing": svc.db.one("SELECT count(*) c FROM catalog WHERE state='archived' AND nas_state='missing'")["c"],
                "last_scan": svc.last_nas_scan,
            },
        }  # fmt: skip

    # ------------------------------------------------------------------- tree
    @app.get("/api/tree")
    def tree(library_id: int, path: str = "", years: int = Query(0, ge=0, le=50),
             offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=2000),
             _: dict = Depends(session)) -> dict[str, Any]:  # fmt: skip
        lib_row = svc.db.one("SELECT * FROM libraries WHERE id=?", (library_id,))
        if not lib_row:
            raise HTTPException(404, "bibliothèque inconnue")
        lib = svc._lib_from_db(lib_row)
        path = path.strip("/")
        parent = svc.db.one(
            "SELECT item_id FROM items WHERE library_id=? AND path=? AND (is_folder=1)",
            (library_id, path),
        )
        if not parent:
            raise HTTPException(404, "dossier introuvable (l'inventaire est-il synchronisé ?)")
        rules = planner.RuleSet.load(svc.db, library_id, lib.lib_cfg)
        now = utcnow()
        # "Old" per child folder = what a run would take there (rules, pins, exclusions), so the
        # badges always agree with the plan and with the archivable view.
        aged, totals = views.old(lib, years), views.totals(lib)
        old = aged.folders
        where, args = "drive_id=? AND parent_id=? AND is_root=0", (lib.drive_id, parent["item_id"])
        live = svc.db.one(f"SELECT count(*) n FROM items WHERE {where}", args)["n"]  # noqa: S608
        out = []
        for r in svc.db.query(
            f"SELECT * FROM items WHERE {where} "  # noqa: S608
            "ORDER BY is_folder DESC, name COLLATE NOCASE, item_id LIMIT ? OFFSET ?",
            (*args, limit, offset),
        ):
            st = planner.item_status(cfg, svc.db, lib, rules, r, now)
            entry = {"id": r["item_id"], "name": r["name"], "path": r["path"],
                     "folder": bool(r["is_folder"]), "size": r["size"], "modified": r["modified"],
                     "web_url": r["web_url"], **st,
                     "selected": rules.selected(r["path"]), "mixed": differing(rules, r["path"])}  # fmt: skip
            if r["is_folder"]:
                old_files, old_bytes = old.get(r["path"], (0, 0))
                files, size = totals.get(r["path"], (0, 0))
                entry.update(old_files=old_files, old_bytes=old_bytes, files=files, bytes=size)
                unchosen = aged.potential.get(r["path"], (0, 0))
                entry.update(unchosen_files=unchosen[0], unchosen_bytes=unchosen[1])
                over = rules.retention.get(r["path"])
                if over:
                    entry["retention_rule"] = over
            out.append(entry)
        # Archived without a shortcut: SharePoint has nothing left, the catalogue still knows it.
        # These come after what is still online.
        prefix = path + "/" if path else ""
        gone = ("library_id=? AND state='archived' AND stub_item_id IS NULL "
                "AND instr(substr(orig_path, ?), '/')=0")  # fmt: skip
        gone_args: list[Any] = [library_id, len(prefix) + 1]
        if path:
            gone += " AND orig_path>=? AND orig_path<?"
            gone_args += [prefix, path + "0"]
        archived = svc.db.one(f"SELECT count(*) n FROM catalog WHERE {gone}", gone_args)["n"]  # noqa: S608
        if len(out) < limit and archived:
            for c in svc.db.query(
                f"SELECT id, item_id, orig_path, name, size, modified FROM catalog WHERE {gone} "  # noqa: S608
                "ORDER BY name COLLATE NOCASE, id LIMIT ? OFFSET ?",
                (*gone_args, limit - len(out), max(0, offset - live)),
            ):
                out.append({"id": c["item_id"], "name": c["name"], "path": c["orig_path"], "folder": False,
                            "size": c["size"], "modified": c["modified"], "web_url": None,
                            "status": "archived", "catalog_id": c["id"],
                            "selected": rules.selected(c["orig_path"]), "mixed": 0})  # fmt: skip
        answer = {"path": path, "items": out, "total": live + archived, "offset": offset,
                  "pinned_by": rules.pinned_by(path), "selected": rules.selected(path),
                  "mixed": differing(rules, path)}  # fmt: skip
        if not path:
            chosen = views.old(lib)
            answer["to_archive"] = {"files": len(chosen.candidates), "bytes": chosen.total_bytes}
            answer["unchosen"] = {"files": chosen.potential_files, "bytes": chosen.potential_bytes}
        return answer

    def differing(rules: planner.RuleSet, path: str) -> int:
        """How many choices inside ``path`` say otherwise than ``path`` itself."""
        here, prefix = rules.selected(path), path.casefold() + "/" if path else ""
        return sum(
            1 for p, on in rules.choices().items() if p and p.startswith(prefix) and on != here
        )

    # ------------------------------------------------------------ selection
    @app.post("/api/selection")
    def select(body: SelectionBody, user: dict = Depends(session)) -> dict[str, Any]:
        """Archive this item (a folder, a file, or the whole library) or not. Whatever had been
        chosen inside it is replaced by this answer."""
        lib_row = svc.db.one("SELECT * FROM libraries WHERE id=?", (body.library_id,))
        if not lib_row:
            raise HTTPException(404, "bibliothèque inconnue")
        lib = svc._lib_from_db(lib_row)
        path = body.path.strip("/")
        item = svc.db.one(
            "SELECT item_id FROM items WHERE library_id=? AND path=?"
            + (" AND is_root=1" if not path else ""),
            (body.library_id, path),
        )
        if not item:
            raise HTTPException(404, "élément introuvable dans l'inventaire")
        key, prefix = path.casefold(), path.casefold() + "/" if path else ""
        for r in svc.db.query("SELECT id, path FROM rules WHERE library_id=? AND kind IN ('never','always')", (body.library_id,)):  # fmt: skip
            p = r["path"].strip("/").casefold()
            if p == key or p.startswith(prefix):
                svc.db.execute("DELETE FROM rules WHERE id=?", (r["id"],))

        def decide(where: str, item_id: str | None) -> None:
            svc.db.execute(
                "INSERT OR REPLACE INTO rules(library_id,path,kind,created_by,created_at,item_id) VALUES (?,?,?,?,?,?)",
                (body.library_id, where, "always" if body.archive else "never", user["u"], iso(utcnow()), item_id),
            )  # fmt: skip

        rules = planner.RuleSet.load(svc.db, body.library_id, lib.lib_cfg)
        if rules.selected(path) != body.archive:
            decide(path, item["item_id"])
        # what the configuration file lists (``only``) is overridden where it says otherwise
        rules = planner.RuleSet.load(svc.db, body.library_id, lib.lib_cfg)
        for folder in lib.lib_cfg.only:
            if folder.casefold().startswith(prefix) and rules.selected(folder) != body.archive:
                decide(folder, None)
        svc.audit.event(
            "rule_set",
            f"{'archivage activé' if body.archive else 'archivage désactivé'} sur {lib.name} /{path}",
            actor=user["u"],
        )
        review = svc.db.get_meta("deletions_confirmed") == "1" and not approval.is_confirmed(
            cfg, svc.db, lib.site_url, lib.name
        )
        return {"ok": True, "needs_review": review}

    @app.get("/api/old")
    def old_files(library_id: int, years: int = Query(0, ge=0, le=50),
                  offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
                  _: dict = Depends(session)) -> dict[str, Any]:  # fmt: skip
        """The files that could be archived, oldest first. ``years`` = 0 applies the configured
        rules; another value only changes what is *shown* (no rule is modified)."""
        lib_row = svc.db.one("SELECT * FROM libraries WHERE id=?", (library_id,))
        if not lib_row:
            raise HTTPException(404, "bibliothèque inconnue")
        lib = svc._lib_from_db(lib_row)
        now = utcnow()
        eligible = views.old(lib)
        shown = views.old(lib, years) if years else eligible
        rules = planner.RuleSet.load(svc.db, library_id, lib.lib_cfg)
        items = []
        for c in shown.candidates[offset : offset + limit]:
            row = svc.db.one("SELECT * FROM items WHERE drive_id=? AND item_id=?", (lib.drive_id, c.item_id))  # fmt: skip
            if not row:
                continue  # removed since the list was computed
            st = planner.item_status(cfg, svc.db, lib, rules, row, now)
            items.append({"id": c.item_id, "name": c.name, "path": c.path, "folder": False,
                          "size": c.size, "modified": c.modified, "web_url": row["web_url"], **st,
                          "status": "archivable" if c.item_id in eligible.ids else "active"})  # fmt: skip
        return {"total": len(shown.candidates), "bytes": shown.total_bytes, "offset": offset,
                "eligible": len(shown.ids & eligible.ids), "unchosen": shown.potential_files,
                "items": items}  # fmt: skip

    # ------------------------------------------------------------------ rules
    @app.get("/api/rules")
    def list_rules(_: dict = Depends(session)) -> list[dict[str, Any]]:
        return [dict(r) for r in svc.db.query(
            "SELECT r.*, l.name AS library FROM rules r JOIN libraries l ON l.id=r.library_id "
            "ORDER BY l.name, r.path")]  # fmt: skip

    @app.post("/api/rules")
    def add_rule(body: RuleBody, user: dict = Depends(session)) -> dict[str, Any]:
        if body.kind == "retention":
            try:
                body.value = str(Retention.parse(body.value or ""))
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
        if not svc.db.one("SELECT 1 FROM libraries WHERE id=?", (body.library_id,)):
            raise HTTPException(404, "bibliothèque inconnue")
        path = body.path.strip("/")
        svc.db.execute(
            "INSERT INTO rules(library_id,path,kind,value,note,created_by,created_at) "
            "VALUES (?,?,?,?,?,?,?) ON CONFLICT(library_id,path,kind) DO UPDATE SET "
            "value=excluded.value, note=excluded.note",
            (body.library_id, path, body.kind, body.value, body.note, user["u"], iso(utcnow())),
        )
        if body.kind != "retention":  # one answer per item
            svc.db.execute(
                "DELETE FROM rules WHERE library_id=? AND path=? AND kind=?",
                (body.library_id, path, "always" if body.kind == "never" else "never"),
            )
        svc.audit.event(
            "rule_set",
            f"{body.kind}={body.value or ''} sur la bibliothèque {body.library_id} /{path}",
            actor=user["u"],
        )
        return {"ok": True}

    @app.delete("/api/rules/{rule_id}")
    def delete_rule(rule_id: int, user: dict = Depends(session)) -> dict[str, bool]:
        old = svc.db.one("SELECT * FROM rules WHERE id=?", (rule_id,))
        svc.db.execute("DELETE FROM rules WHERE id=?", (rule_id,))
        if old:
            svc.audit.event(
                "rule_removed",
                f"{old['kind']} sur la bibliothèque {old['library_id']} /{old['path']}",
                actor=user["u"],
            )
        return {"ok": True}

    @app.get("/api/rules/export")
    def export_rules(_: dict = Depends(session)) -> PlainTextResponse:
        rules: dict[str, list[dict[str, Any]]] = {}
        for r in svc.db.query("SELECT r.*, l.name AS library, l.site_url FROM rules r "
                              "JOIN libraries l ON l.id=r.library_id ORDER BY l.site_url, l.name, r.path"):  # fmt: skip
            key = f"{r['site_url']}|{r['library']}"
            item: dict[str, Any] = {"path": r["path"] or "/", "kind": r["kind"]}
            if r["value"]:
                item["retention"] = r["value"]
            if r["note"]:
                item["note"] = r["note"]
            rules.setdefault(key, []).append(item)
        doc = {"rules": [{"site": k.split("|")[0], "library": k.split("|")[1], "items": v}
                         for k, v in rules.items()]}  # fmt: skip
        return PlainTextResponse(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False),
                                 media_type="text/yaml")  # fmt: skip

    # ------------------------------------------------------------ catalogue
    @app.get("/api/catalog")
    def catalog(q: str = "", state: str = "", limit: int = 100, offset: int = 0,
                _: dict = Depends(session)) -> dict[str, Any]:  # fmt: skip
        limit = max(1, min(limit, 500))
        where, params = ["1=1"], []
        if q:
            where.append("(c.orig_path LIKE ? ESCAPE '\\' OR c.name LIKE ? ESCAPE '\\')")
            like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            params += [like, like]
        if state == "nas_modified":
            where.append("c.state='archived' AND c.nas_state='modified'")
        elif state:
            where.append("c.state=?")
            params.append(state)
        base = f"FROM catalog c JOIN libraries l ON l.id=c.library_id WHERE {' AND '.join(where)}"  # noqa: S608
        total = svc.db.one(f"SELECT count(*) n {base}", params)["n"]  # noqa: S608
        rows = svc.db.query(
            f"SELECT c.id,c.orig_path,c.name,c.state,c.size,c.modified,c.archived_at,c.error,"  # noqa: S608
            f"c.attempts,l.name AS library,c.dest_rel_path,c.nas_state,c.nas_seen_at {base} ORDER BY c.id DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        )
        return {"total": total, "items": [dict(r) for r in rows]}

    def need_writable() -> None:
        """A restoration writes into SharePoint: say so at once, not in a failed job later."""
        if not cfg.deletions_allowed:
            raise HTTPException(
                409,
                "la restauration écrit dans SharePoint : passez d'abord en mode Réel "
                "(Paramètres → Mode et sécurité)",
            )

    @app.post("/api/catalog/{cid}/restore")
    def restore_item(cid: int, user: dict = Depends(session)) -> dict[str, Any]:
        need_writable()
        row = svc.db.one("SELECT state, nas_state FROM catalog WHERE id=?", (cid,))
        if not row or row["state"] not in ("archived", "deleted"):
            raise HTTPException(409, "seuls les fichiers archivés peuvent être restaurés")
        if row["nas_state"] == "modified":
            raise HTTPException(409, "modifié sur le NAS : remontez plutôt la version du NAS")
        svc.audit.event("restore_requested", f"catalogue n° {cid}", actor=user["u"])
        return {"job": svc.queue_job("restore", catalog_id=cid, who=user["u"])}

    @app.post("/api/catalog/{cid}/push-nas")
    def push_nas_version(cid: int, user: dict = Depends(session)) -> dict[str, Any]:
        """The file was edited on the NAS: put *that* version back in SharePoint."""
        need_writable()
        row = svc.db.one("SELECT state, nas_state FROM catalog WHERE id=?", (cid,))
        if not row or row["state"] != "archived" or row["nas_state"] != "modified":
            raise HTTPException(409, "ce fichier n'a pas été modifié sur le NAS")
        svc.audit.event(
            "restore_requested", f"catalogue n° {cid} (version du NAS)", actor=user["u"]
        )
        return {"job": svc.queue_job("restore", catalog_id=cid, who=user["u"])}

    @app.post("/api/restore-folder")
    def restore_folder(body: FolderRestoreBody, user: dict = Depends(session)) -> dict[str, Any]:
        """Bring a whole folder back: preview the count and size, then queue it once confirmed."""
        path = body.path.strip("/")
        like = path.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        rows = svc.db.query(
            "SELECT id, size, nas_state FROM catalog WHERE library_id=? AND state='archived' "
            "AND (? = '' OR orig_path = ? OR orig_path LIKE ? ESCAPE '\\')",
            (body.library_id, path, path, like + "/%"),
        )
        info = {
            "files": len(rows),
            "bytes": sum(int(r["size"] or 0) for r in rows),
            "edited_on_nas": sum(1 for r in rows if r["nas_state"] == "modified"),
        }
        if not body.confirm:
            return {**info, "queued": 0}
        need_writable()
        if len(rows) > 5000:
            raise HTTPException(
                413, "plus de 5000 fichiers : restaurez les sous-dossiers un par un"
            )
        for r in rows:
            svc.queue_job("restore", catalog_id=r["id"], who=user["u"])
        svc.audit.event(
            "restore_requested",
            f"dossier '{path or '/'}' : {info['files']} fichier(s), {info['edited_on_nas']} modifié(s) sur le NAS",
            actor=user["u"],
        )
        return {**info, "queued": len(rows)}

    @app.post("/api/catalog/{cid}/retry")
    def retry_item(cid: int, _: dict = Depends(session)) -> dict[str, bool]:
        svc.db.execute("UPDATE catalog SET state=CASE WHEN state='failed' THEN 'detected' ELSE state END, "
                       "attempts=0, error=NULL WHERE id=?", (cid,))  # fmt: skip
        return {"ok": True}

    @app.post("/api/items/archive")
    def archive_now(body: ArchiveBody, user: dict = Depends(session)) -> dict[str, Any]:
        jobs = [svc.queue_job("archive", item_id=i, who=user["u"]) for i in body.item_ids]
        svc.audit.event(
            "archive_requested",
            f"{len(body.item_ids)} élément(s)",
            actor=user["u"],
            mode=cfg.effective_mode,
        )
        return {"jobs": jobs, "dry_run": cfg.effective_mode == "dry-run"}

    # ----------------------------------------------------------------- journal
    @app.get("/api/journal")
    def journal(limit: int = 200, offset: int = 0, action: str = "", q: str = "",
                _: dict = Depends(session)) -> list[dict[str, Any]]:  # fmt: skip
        return svc.audit.tail(max(1, min(limit, 2000)), offset=max(0, offset),
                              action=action or None, query=q or None)  # fmt: skip

    @app.get("/api/journal/download")
    def journal_download(format: str = "log", _: dict = Depends(session)) -> FileResponse:  # noqa: A002
        """The whole permanent journal as a file (human-readable .log or machine-readable .jsonl)."""
        if format not in ("log", "jsonl"):
            raise HTTPException(422, "le format doit être « log » ou « jsonl »")
        f = svc.audit.text if format == "log" else svc.audit.jsonl
        if not f.exists():
            raise HTTPException(404, "le journal est encore vide")
        return FileResponse(
            f, media_type="text/plain; charset=utf-8", filename=f"sharecellar-journal.{format}"
        )

    @app.get("/api/journal/verify")
    def journal_verify(_: dict = Depends(session)) -> dict[str, Any]:
        ok, n, msg = svc.audit.verify()
        return {"ok": ok, "lines": n, "message": msg}

    @app.get("/api/runs")
    def runs(_: dict = Depends(session)) -> list[dict[str, Any]]:
        return [dict(r) for r in svc.db.query("SELECT * FROM runs ORDER BY id DESC LIMIT 100")]

    @app.get("/api/jobs")
    def jobs(_: dict = Depends(session)) -> list[dict[str, Any]]:
        return [dict(r) for r in svc.db.query("SELECT * FROM jobs ORDER BY id DESC LIMIT 100")]

    # ---------------------------------------------------------------- actions
    def _bg(name: str, fn) -> dict[str, Any]:  # type: ignore[no-untyped-def]
        if not cfg.configured:
            raise HTTPException(409, "ShareCellar n'est pas encore connecté à Microsoft 365")
        if svc.run_lock.locked():
            raise HTTPException(409, "une opération est déjà en cours")
        threading.Thread(target=fn, name=name, daemon=True).start()
        return {"started": name}

    @app.post("/api/run")
    def run_now(user: dict = Depends(session)) -> dict[str, Any]:
        return _bg("run", lambda: svc.run_now(f"web:{user['u']}"))

    @app.post("/api/sync")
    def sync(_: dict = Depends(session)) -> dict[str, Any]:
        return _bg("sync", svc.sync_only)

    @app.get("/api/plan")
    def plan(offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
             _: dict = Depends(session)) -> dict[str, Any]:  # fmt: skip
        result, pid = views.plan()
        return {
            "plan_id": pid, "count": len(result.candidates), "bytes": result.total_bytes,
            "human": human_size(result.total_bytes),
            "skipped": dict(result.skipped),
            "choices": [{"library": f"{lib.site_cfg.label or lib.site_url.rstrip('/').rsplit('/', 1)[-1]} / {lib.name}",
                         **chosen_in(lib.id, lib.lib_cfg)}
                        for lib in svc.configured_libraries() if lib.site_cfg.enabled],
            "mode": cfg.effective_mode, "deletions_allowed": cfg.deletions_allowed,
            "confirmed": not approval.unconfirmed(cfg, svc.db, svc.plan_scope(pid)),
            "offset": offset,
            "items": [{"library": c.library.name, "path": c.path, "size": c.size,
                       "modified": c.modified, "rule": c.rule}
                      for c in result.candidates[offset : offset + limit]],
        }  # fmt: skip

    @app.post("/api/confirm-deletions")
    def confirm(body: ConfirmBody, user: dict = Depends(session)) -> dict[str, bool]:
        row = svc.db.one("SELECT pw_hash FROM users WHERE username=?", (user["u"],))
        if not row or not verify_password(body.password, row["pw_hash"]):
            raise HTTPException(403, "mot de passe incorrect")
        if not cfg.deletions_allowed:
            raise HTTPException(
                409,
                "la configuration n'autorise pas les suppressions "
                "(le mode doit être « live » et safety.allow_deletions à true)",
            )
        try:
            svc.confirm_deletions(body.plan_id, user["u"])
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        return {"ok": True}

    @app.post("/api/revoke-deletions")
    def revoke(user: dict = Depends(session)) -> dict[str, bool]:
        svc.revoke_deletions(user["u"])
        return {"ok": True}

    @app.post("/api/kill")
    def kill(body: KillBody, user: dict = Depends(session)) -> dict[str, bool]:
        p = Path(cfg.safety.kill_switch_file)
        if body.on:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(
                f"arrêt demandé depuis l'interface web le {iso(utcnow())}\n", encoding="utf-8"
            )
        else:
            p.unlink(missing_ok=True)
        svc.audit.event("emergency_stop" if body.on else "emergency_stop_lifted", actor=user["u"])
        return {"ok": True}

    @app.post("/api/password")
    def change_password(body: dict[str, str], user: dict = Depends(session)) -> dict[str, bool]:
        row = svc.db.one("SELECT pw_hash FROM users WHERE username=?", (user["u"],))
        if not row or not verify_password(body.get("current", ""), row["pw_hash"]):
            raise HTTPException(403, "mot de passe actuel incorrect")
        try:
            new = hash_password(body.get("new", ""))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        svc.db.execute("UPDATE users SET pw_hash=? WHERE username=?", (new, user["u"]))
        svc.audit.event("password_changed", actor=user["u"])
        return {"ok": True}

    register_settings(app, svc, session)
    register_alerts(app, svc, session)
    register_identity(app, svc, session)

    # -------------------------------------------------------------- static SPA
    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/static/{name:path}", include_in_schema=False)
    def static(name: str) -> FileResponse:
        root = STATIC.resolve()
        p = (STATIC / name).resolve()
        if root not in p.parents or not p.is_file() or p.suffix not in STATIC_TYPES:
            raise HTTPException(404)
        resp = FileResponse(p)
        # fonts never change; app.js/style.css change with every release: revalidate them each time
        resp.headers["Cache-Control"] = (
            "public, max-age=2592000, immutable" if p.suffix == ".woff2" else "no-cache"
        )
        return resp

    @app.get("/healthz", include_in_schema=False)
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    _ = parse_iso, MIN_PASSWORD_LEN  # re-exported helpers kept for future endpoints
    return app
