"""Settings page API: which SharePoint sites to archive, retention, NAS folders, schedule; log files.

Everything here edits ``<data_dir>/settings.yaml`` (see ``config.MANAGED_KEYS``). The mode and the
deletion settings ask for the password to go live; credentials and paths are deliberately NOT
editable here: they stay in the read-only ``config.yaml``, or are set up once by the connection
assistant (``identity_api``).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from ..config import ConfigError, build_config, effective_raw, load_raw, read_settings
from ..graph.api import GraphError
from ..service import Service
from .security import verify_password

LOG_NAME = re.compile(r"^(runs/)?[A-Za-z0-9._-]+\.(log|jsonl)$")


class LibraryBody(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    retention: str | None = None
    exclude: list[str] = Field(default_factory=list, max_length=100)
    folder: str | None = Field(default=None, max_length=300)
    only: list[str] = Field(default_factory=list, max_length=100)
    opt_in: bool = False


class SiteBody(BaseModel):
    url: str = Field(max_length=500)
    label: str | None = Field(default=None, max_length=100)
    enabled: bool = True
    folder: str | None = Field(default=None, max_length=300)
    retention: str | None = None
    shortcuts: bool | None = None
    libraries: list[LibraryBody] = Field(min_length=1, max_length=50)


class GeneralBody(BaseModel):
    retention: str | None = None
    schedule: str | None = Field(default=None, max_length=100)
    unc_prefix: str | None = Field(default=None, max_length=300)
    nas_mode: str | None = Field(default=None, pattern="^(manual|auto)$")
    settle_minutes: int | None = Field(default=None, ge=1, le=10080)
    scan_minutes: int | None = Field(default=None, ge=1, le=1440)
    shortcuts: bool | None = None


class ModeBody(BaseModel):
    mode: str = Field(pattern="^(dry-run|copy|live)$")
    deletion_method: str = Field(pattern="^(recycle_bin|permanent)$")
    max_deletions_per_run: int = Field(ge=0, le=100_000)
    password: str = Field(default="", max_length=256)


class DiscoverBody(BaseModel):
    url: str = Field(max_length=500)


def _site_dict(b: SiteBody) -> dict[str, Any]:
    d = b.model_dump(exclude_none=True)
    d["libraries"] = [lb.model_dump(exclude_none=True) for lb in b.libraries]
    return d


def register(app: FastAPI, svc: Service, session: Callable[..., dict[str, Any]]) -> None:
    cfg = svc.cfg

    def current_sites() -> list[dict[str, Any]]:
        return [s.model_dump(exclude_none=True, mode="json") for s in cfg.sites]

    def validate(sites: list[dict[str, Any]], general: dict[str, Any] | None = None):  # type: ignore[no-untyped-def]
        """The configuration that would result (raises ConfigError with a readable message)."""
        if svc.config_path is None:
            raise ConfigError(
                "cette instance a été démarrée sans chemin de fichier de configuration"
            )
        overlay: dict[str, Any] = {"sites": sites, **(general or {})}
        return build_config(effective_raw(load_raw(svc.config_path), overlay), "settings")

    def save(changes: dict[str, Any], who: str) -> None:
        try:
            svc.update_settings(changes, who)
        except ConfigError as exc:
            raise HTTPException(422, str(exc)) from exc

    def active_libraries() -> set[tuple[str, str]]:
        return {
            (s.url.lower(), lb.name.lower()) for s in cfg.sites if s.enabled for lb in s.libraries
        }

    def save_sites(sites: list[dict[str, Any]], who: str) -> bool:
        """Save, and read the inventory of whatever is new. True when that was started."""
        before = active_libraries()
        save({"sites": sites}, who)
        if active_libraries() <= before:
            return False
        svc.sync_in_background()
        return True

    def library_stats() -> dict[tuple[str, str], dict[str, Any]]:
        out: dict[tuple[str, str], dict[str, Any]] = {}
        for r in svc.db.query("SELECT * FROM libraries"):
            archived = svc.db.one(
                "SELECT count(*) n, coalesce(sum(size),0) b FROM catalog WHERE library_id=? AND state='archived'",
                (r["id"],),
            )
            tracked = svc.db.one(
                "SELECT count(*) n FROM catalog WHERE library_id=? AND state IN ('stored','verified','deleted','archived')",
                (r["id"],),
            )
            out[(r["site_url"].lower(), r["name"].lower())] = {
                "id": r["id"], "last_sync": r["last_sync"], "quota_used": r["quota_used"],
                "files": svc.db.one("SELECT count(*) c FROM items WHERE library_id=? AND is_folder=0 AND is_root=0", (r["id"],))["c"],
                "archived": archived["n"], "archived_bytes": archived["b"], "tracked": tracked["n"],
            }  # fmt: skip
        return out

    def snapshot() -> dict[str, Any]:
        stats = library_stats()
        sites = []
        for s in cfg.sites:
            libs = []
            for lb in s.libraries:
                st = stats.get((s.url.lower(), lb.name.lower()), {})
                parts = cfg.archive_parts(s, lb)
                libs.append({
                    "name": lb.name, "retention": lb.retention, "exclude": lb.exclude, "folder": lb.folder, "only": lb.only, "opt_in": lb.opt_in,
                    "path": "/" + "/".join(parts), "effective_retention": lb.retention or s.retention or cfg.defaults.retention,
                    **st,
                })  # fmt: skip
            sites.append({
                "url": s.url, "label": s.label, "enabled": s.enabled, "folder": s.folder,
                "retention": s.retention, "shortcuts": s.shortcuts, "name": s.label or s.url.rstrip("/").rsplit("/", 1)[-1],
                "libraries": libs,
            })  # fmt: skip
        raw = {}
        try:
            if svc.config_path:
                raw = load_raw(svc.config_path)
        except ConfigError:
            pass
        return {
            "editable": svc.config_path is not None, "source": svc.settings_source(),
            "mode": cfg.effective_mode, "archive_root": cfg.destination.root,
            "forced_dry_run": cfg.forced_dry_run, "max_deletions_per_run": cfg.defaults.max_deletions_per_run,
            "unc_prefix": cfg.destination.unc_prefix, "sidecars": cfg.destination.sidecars,
            "logs_dir": str(svc.audit.dir), "tenant_host": _tenant_host(cfg.sites, raw),
            "defaults": {"retention": cfg.defaults.retention, "schedule": cfg.defaults.schedule,
                         "shortcuts": cfg.stub.enabled},
            "nas_edits": cfg.nas_edits.model_dump(),
            "safety": {"allow_deletions": cfg.safety.allow_deletions, "deletion_method": cfg.safety.deletion_method},
            "sites": sites,
        }  # fmt: skip

    @app.get("/api/settings")
    def get_settings(_: dict = Depends(session)) -> dict[str, Any]:
        return snapshot()

    @app.post("/api/settings/discover")
    def discover(body: DiscoverBody, _: dict = Depends(session)) -> dict[str, Any]:
        u = urlparse(body.url.strip())
        known = {urlparse(x.url).netloc for x in cfg.sites}
        if (
            u.scheme != "https"
            or not (u.netloc.endswith(".sharepoint.com") or u.netloc in known)
            or not u.path.strip("/")
        ):
            raise HTTPException(
                422, "adresse attendue du type https://<société>.sharepoint.com/sites/<nom>"
            )
        url = f"https://{u.netloc}{u.path.rstrip('/')}"
        if not cfg.configured:
            raise HTTPException(
                409, "connectez d'abord ShareCellar à Microsoft 365 (Paramètres → Connexion)"
            )
        try:
            info = svc.graph.resolve_site(url)
            drives = svc.graph.list_drives(info["id"])
        except GraphError as exc:
            if exc.status in (401, 403, 404):
                raise HTTPException(
                    400,
                    "ShareCellar ne peut pas lire ce site. Vérifiez l'adresse et que l'application Entra "
                    "a reçu l'accès à ce site (Sites.Selected, voir le guide « Application Entra »).",
                ) from exc
            raise HTTPException(502, f"SharePoint a répondu : {exc}") from exc
        libs = [{"name": d["name"]} for d in drives if d.get("type") in (None, "documentLibrary")]
        return {
            "url": url,
            "name": info.get("name") or u.path.rsplit("/", 1)[-1],
            "libraries": libs,
        }

    @app.post("/api/settings/preview")
    def preview(body: SiteBody, _: dict = Depends(session)) -> dict[str, Any]:
        """Where would this site go on the NAS, and is it valid? (nothing is saved)"""
        site = _site_dict(body)
        sites = [s for s in current_sites() if s["url"].lower() != body.url.lower().rstrip("/")] + [
            site
        ]
        try:
            new = validate(sites)
            svc.keep_archived_in_place(new)
        except ConfigError as exc:
            return {"ok": False, "error": str(exc).split("\n", 1)[-1].strip(), "paths": []}
        found = next(s for s in new.sites if s.url.lower() == body.url.lower().rstrip("/"))
        return {"ok": True, "error": "", "paths": [
            {"library": lb.name, "path": "/" + "/".join(new.archive_parts(found, lb))} for lb in found.libraries]}  # fmt: skip

    @app.post("/api/settings/sites")
    def add_site(body: SiteBody, user: dict = Depends(session)) -> dict[str, bool]:
        url = body.url.rstrip("/")
        if any(s["url"].lower() == url.lower() for s in current_sites()):
            raise HTTPException(409, "ce site est déjà configuré")
        return {"ok": True, "syncing": save_sites([*current_sites(), _site_dict(body)], user["u"])}

    @app.put("/api/settings/sites")
    def update_site(body: SiteBody, user: dict = Depends(session)) -> dict[str, bool]:
        url = body.url.rstrip("/")
        sites = current_sites()
        for i, s in enumerate(sites):
            if s["url"].lower() == url.lower():
                sites[i] = _site_dict(body)
                break
        else:
            raise HTTPException(404, "site inconnu")
        return {"ok": True, "syncing": save_sites(sites, user["u"])}

    @app.delete("/api/settings/sites")
    def delete_site(url: str, user: dict = Depends(session)) -> dict[str, bool]:
        sites = current_sites()
        keep = [s for s in sites if s["url"].lower() != url.rstrip("/").lower()]
        if len(keep) == len(sites):
            raise HTTPException(404, "site inconnu")
        busy = svc.db.one(
            "SELECT count(*) n FROM catalog c JOIN libraries l ON l.id=c.library_id "
            "WHERE lower(l.site_url)=? AND c.state IN ('stored','verified','deleted','archived')",
            (url.rstrip("/").lower(),),
        )["n"]
        if busy:
            raise HTTPException(
                409,
                f"{busy} fichier(s) de ce site sont archivés : le retirer les rendrait orphelins (les restaurations en ont besoin). "
                "Mettez-le plutôt en pause (désactivez-le).",
            )
        save({"sites": keep}, user["u"])
        return {"ok": True}

    @app.put("/api/settings/general")
    def update_general(body: GeneralBody, user: dict = Depends(session)) -> dict[str, bool]:
        changes: dict[str, Any] = {}
        if body.retention is not None or body.schedule is not None:
            changes["defaults"] = {
                k: v for k, v in (("retention", body.retention), ("schedule", body.schedule)) if v
            }
        nas = {k: v for k, v in (("mode", body.nas_mode), ("settle_minutes", body.settle_minutes),
                                 ("scan_minutes", body.scan_minutes)) if v is not None}  # fmt: skip
        if nas:
            changes["nas_edits"] = nas
        if body.unc_prefix is not None:
            changes["destination"] = {"unc_prefix": body.unc_prefix.strip()}
        if body.shortcuts is not None:
            changes["stub"] = {"enabled": body.shortcuts}
        if not changes:
            raise HTTPException(422, "rien à modifier")
        save(changes, user["u"])
        return {"ok": True}

    @app.put("/api/settings/mode")
    def change_mode(body: ModeBody, user: dict = Depends(session)) -> dict[str, bool]:
        if body.mode == "live":
            row = svc.db.one("SELECT pw_hash FROM users WHERE username=?", (user["u"],))
            if not row or not verify_password(body.password, row["pw_hash"]):
                raise HTTPException(403, "mot de passe incorrect")
            if body.max_deletions_per_run < 1:
                raise HTTPException(
                    422, "en mode Réel, le plafond de suppressions doit valoir au moins 1"
                )
        try:
            svc.change_mode(body.mode, body.deletion_method, body.max_deletions_per_run, user["u"])
        except ConfigError as exc:
            raise HTTPException(409, str(exc)) from exc
        return {"ok": True}

    # ------------------------------------------------------------------ logs
    def log_files() -> list[dict[str, Any]]:
        root = svc.audit.dir
        out: list[dict[str, Any]] = []
        for name in ("journal.log", "runs.log", "journal.jsonl"):
            f = root / name
            if f.is_file():
                st = f.stat()
                out.append({"name": name, "size": st.st_size, "modified": st.st_mtime})
        runs = (
            sorted((root / "runs").glob("*.log"), reverse=True) if (root / "runs").is_dir() else []
        )
        for f in runs[:300]:
            st = f.stat()
            out.append({"name": f"runs/{f.name}", "size": st.st_size, "modified": st.st_mtime})
        return out

    @app.get("/api/logs")
    def logs(_: dict = Depends(session)) -> dict[str, Any]:
        return {"dir": str(svc.audit.dir), "files": log_files()}

    @app.get("/api/logs/file")
    def log_file(name: str, view: bool = False, _: dict = Depends(session)) -> Any:
        if not LOG_NAME.match(name) or ".." in name:
            raise HTTPException(422, "nom de journal invalide")
        f = Path(svc.audit.dir) / name
        if not f.is_file():
            raise HTTPException(404, "journal introuvable")
        if view:  # the end of the file, for display in the page
            size = f.stat().st_size
            with open(f, "rb") as fh:
                fh.seek(max(0, size - 200_000))
                data = fh.read().decode("utf-8", "replace")
            if size > 200_000:
                data = data.split("\n", 1)[-1]
            return PlainTextResponse(data)
        return FileResponse(f, media_type="text/plain; charset=utf-8", filename=f.name)


def _tenant_host(sites: list[Any], raw: dict[str, Any]) -> str:
    for s in sites:
        return urlparse(s.url).netloc
    return ""


_ = read_settings  # re-exported for tests
