"""Restore an archived file to its original SharePoint location, with verification."""

from __future__ import annotations

import configparser
import json
import logging
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..auditlog import AuditLog
from ..config import AppConfig
from ..db import Database
from ..graph.api import GraphAPI, GraphNotFound
from ..quickxorhash import quickxor_file
from ..util import iso, utcnow
from .archiver import SIDECAR_SUFFIX

log = logging.getLogger("sharecellar.restore")


class RestoreError(Exception):
    pass


def find_catalog(db: Database, cfg: AppConfig, ref: str) -> Any:
    """Locate a catalog row from an id, a stub file, an archived path or a library path."""
    ref = ref.strip().strip('"')
    if ref.isdigit():
        return db.one("SELECT * FROM catalog WHERE id=?", (int(ref),))
    p = Path(ref)
    if p.is_file() and p.suffix.lower() in {".url", ".txt"}:
        text = p.read_text(encoding="utf-8", errors="replace")
        cp = configparser.ConfigParser()
        try:
            cp.read_string(text)
            return db.one(
                "SELECT * FROM catalog WHERE id=?", (int(cp["ShareCellar"]["CatalogId"]),)
            )
        except (configparser.Error, KeyError, ValueError):
            pass
    norm = ref.replace("\\", "/").strip("/")
    row = db.one(
        "SELECT * FROM catalog WHERE dest_rel_path=? OR sidecar_rel_path=? OR orig_path=? "
        "OR (stub_name IS NOT NULL AND orig_path || substr(stub_name, length(name)+1) = ?) "
        "ORDER BY id DESC",
        (norm, norm, norm, norm),
    )
    if row:
        return row
    # "<library>/<path>" form
    for lib in db.query("SELECT name FROM libraries"):
        prefix = lib["name"].lower() + "/"
        if norm.lower().startswith(prefix):
            return db.one(
                "SELECT * FROM catalog WHERE lower(orig_path)=? ORDER BY id DESC",
                (norm[len(prefix) :].lower(),),
            )
    return None


def restore(
    cfg: AppConfig,
    db: Database,
    graph: GraphAPI,
    audit: AuditLog,
    catalog_id: int,
    *,
    rename_on_conflict: bool = False,
    use_nas_version: bool = False,
    run_id: int | None = None,
) -> dict[str, Any]:
    """Put an archived file back in SharePoint.

    ``use_nas_version``: the file was worked on directly on the NAS, so its hash no longer matches
    the catalog. Push *that* version (it is verified by hash after the upload, as always) and
    date it with its real last-modification time on the NAS.
    """
    t0 = time.monotonic()
    row = db.one("SELECT * FROM catalog WHERE id=?", (catalog_id,))
    if row is None:
        raise RestoreError(f"entrée de catalogue {catalog_id} introuvable")
    if row["state"] not in {"archived", "deleted"}:
        raise RestoreError(
            f"l'entrée {catalog_id} est à l'état {row['state']!r} : seuls les fichiers archivés peuvent être restaurés"
        )
    lib = db.one("SELECT * FROM libraries WHERE id=?", (row["library_id"],))
    src = Path(cfg.destination.root) / row["dest_rel_path"]
    if not src.is_file():
        raise RestoreError(f"fichier archivé introuvable sur le NAS : {src}")
    digest = quickxor_file(str(src))
    edited = digest != row["quickxor"]
    if edited and not use_nas_version:
        raise RestoreError(
            "la copie archivée est corrompue (empreinte différente du catalogue) ; restauration refusée. "
            "Si elle a été modifiée sur le NAS volontairement, remontez plutôt la version du NAS."
        )
    if getattr(graph, "read_only", True):
        raise RestoreError(
            "mode lecture seule : la restauration écrit dans SharePoint. Passez en mode « live » "
            "(avec safety.allow_deletions) pour l'activer."
        )
    meta: dict[str, Any] = {}
    sc = Path(cfg.destination.root) / (row["sidecar_rel_path"] or "")
    if row["sidecar_rel_path"] and sc.is_file():
        meta = json.loads(sc.read_text(encoding="utf-8"))

    drive = row["drive_id"]
    parent = (graph.get_item(drive, "root") or {})["id"]
    for folder in row["orig_path"].split("/")[:-1]:
        nxt = graph.child_by_name(drive, parent, folder)
        parent = (nxt or graph.create_folder(drive, parent, folder))["id"]

    name = row["name"]
    existing = graph.child_by_name(drive, parent, name)
    item: dict[str, Any]
    if (
        existing
        and ((existing.get("file") or {}).get("hashes") or {}).get("quickXorHash") == digest
    ):
        item = existing  # a previous (interrupted) restore already put it back
    else:
        if existing:
            if not rename_on_conflict:
                raise RestoreError(
                    f"{name!r} existe déjà à l'emplacement d'origine avec un contenu différent ; "
                    "ajoutez --rename pour restaurer sous forme de copie"
                )
            stem, dot, ext = name.rpartition(".")
            name = f"{stem} (restauré){dot}{ext}" if dot else f"{name} (restauré)"
        item = graph.upload(drive, parent, name, src)
    got = ((item.get("file") or {}).get("hashes") or {}).get("quickXorHash")
    if got is None:
        got = (
            ((graph.get_item(drive, item["id"]) or {}).get("file") or {}).get("hashes") or {}
        ).get("quickXorHash")
    if got != digest:
        raise RestoreError(
            "le fichier envoyé ne correspond pas à l'archive (empreinte différente) ; raccourci conservé"
        )
    f = meta.get("file", {})
    if edited:
        nas_mtime = iso(datetime.fromtimestamp(src.stat().st_mtime, tz=UTC))
        graph.set_file_times(drive, item["id"], f.get("created") or row["created"], nas_mtime)
    elif f.get("modified"):
        graph.set_file_times(drive, item["id"], f.get("created"), f.get("modified"))
    if row["stub_item_id"]:
        try:
            graph.delete_item(drive, row["stub_item_id"], None, permanent=False)
        except GraphNotFound:
            pass
    db.execute(
        "UPDATE catalog SET state='restored', restored_at=?, updated_at=?, nas_state=NULL, "
        "restored_item_id=? WHERE id=?",
        (iso(utcnow()), iso(utcnow()), item["id"], catalog_id),
    )
    audit.write(
        "restored", run_id=run_id, mode="live", site=lib["site_url"], library=lib["name"],
        path=row["orig_path"], item_id=item["id"],
        size=src.stat().st_size if edited else row["size"], quickxor=digest,
        modified=row["modified"], rule="restore", duration_ms=int((time.monotonic() - t0) * 1000),
        detail=(
            f"nouvel identifiant {item['id']} ; copie du NAS conservée ; version modifiée sur le NAS remontée "
            f"(empreinte du catalogue {row['quickxor']} -> {digest})"
            if edited
            else f"nouvel identifiant {item['id']} ; copie du NAS conservée"
        ),
    )  # fmt: skip
    return {"item_id": item["id"], "name": name, "path": row["orig_path"], "hash": digest}


def sidecar_for(cfg: AppConfig, row: Any) -> dict[str, Any] | None:
    if not row["sidecar_rel_path"]:
        return None
    p = Path(cfg.destination.root) / row["sidecar_rel_path"]
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None


__all__ = ["RestoreError", "find_catalog", "restore", "sidecar_for", "SIDECAR_SUFFIX"]
