"""Work done directly on archived files, on the NAS.

SharePoint is for today's work, the NAS holds what nobody touched for years. Sometimes someone has
to open an old file through its shortcut and change it. The archive copy then no longer matches the
catalog. This module notices it (cheaply: size and date first, the hash only when they differ),
journals it, and, depending on ``nas_edits.mode``, either leaves the decision to a person
("modified on the NAS" in the web UI) or pushes the file back to SharePoint once it has been left
alone for a while (the file is active again, so SharePoint is where it belongs).
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ..auditlog import AuditLog
from ..config import AppConfig
from ..db import Database
from ..graph.api import GraphAPI
from ..quickxorhash import quickxor_file
from ..util import iso, parse_iso, utcnow
from .restore import RestoreError, restore

log = logging.getLogger("sharecellar.nasedits")

MTIME_TOLERANCE_S = 2.0  # file systems round timestamps differently
MAX_AUTO_ATTEMPTS = 3  # then a person has to look (the error is shown in the catalog)


def _audit_row(audit: AuditLog, action: str, row: sqlite3.Row, cfg: AppConfig, **kw: Any) -> None:
    audit.write(
        action, site=row["site_url"], library=row["lib_name"], path=row["orig_path"],
        item_id=row["item_id"], mode=cfg.effective_mode, **kw,
    )  # fmt: skip


def scan(cfg: AppConfig, db: Database, audit: AuditLog) -> dict[str, int]:
    """Compare every archived file on the NAS with the catalog. Read-only: never touches SharePoint."""
    counts = {"checked": 0, "modified": 0, "missing": 0, "restored_to_original": 0}
    root = Path(cfg.destination.root)
    rows = db.query(
        "SELECT c.*, l.site_url, l.name AS lib_name FROM catalog c "
        "JOIN libraries l ON l.id=c.library_id "
        "WHERE c.state='archived' AND c.dest_rel_path IS NOT NULL"
    )
    for row in rows:
        counts["checked"] += 1
        try:
            st = (root / row["dest_rel_path"]).stat()
        except OSError:
            if row["nas_state"] != "missing":
                db.execute(
                    "UPDATE catalog SET nas_state='missing', nas_seen_at=? WHERE id=?",
                    (iso(utcnow()), row["id"]),
                )
                _audit_row(
                    audit, "nas_missing", row, cfg, detail="fichier archivé introuvable sur le NAS"
                )
            counts["missing"] += 1
            continue
        base = parse_iso(row["modified"])
        as_archived = st.st_size == row["size"] and (
            base is None or abs(st.st_mtime - base.timestamp()) <= MTIME_TOLERANCE_S
        )
        memo = (
            row["nas_quickxor"]
            if row["nas_mtime"] == st.st_mtime and row["nas_size"] == st.st_size
            else None
        )
        if memo:
            digest = memo  # examined already, unchanged since: no need to read it again
        elif as_archived:
            digest = row["quickxor"]
        else:
            digest = quickxor_file(str(root / row["dest_rel_path"]))
        if digest != row["quickxor"]:
            counts["modified"] += 1
            new_content = row["nas_state"] != "modified" or row["nas_quickxor"] != digest
            if new_content or row["nas_mtime"] != st.st_mtime or row["nas_size"] != st.st_size:
                # also when only the date moved (saved again): the "left alone" clock restarts
                db.execute(
                    "UPDATE catalog SET nas_state='modified', nas_mtime=?, nas_size=?, "
                    "nas_quickxor=?, nas_seen_at=?, attempts=CASE WHEN ? THEN 0 ELSE attempts END, "
                    "error=CASE WHEN ? THEN NULL ELSE error END WHERE id=?",
                    (st.st_mtime, st.st_size, digest, iso(utcnow()), new_content, new_content,
                     row["id"]),
                )  # fmt: skip
            if new_content:
                _audit_row(
                    audit, "nas_modified", row, cfg, size=st.st_size, quickxor=digest,
                    modified=iso(datetime.fromtimestamp(st.st_mtime, tz=UTC)),
                    detail=f"modifié sur le NAS (empreinte du catalogue {row['quickxor']})",
                )  # fmt: skip
        elif row["nas_state"]:
            db.execute("UPDATE catalog SET nas_state=NULL WHERE id=?", (row["id"],))
            counts["restored_to_original"] += 1
    return counts


def promote_due(
    cfg: AppConfig, db: Database, graph: GraphAPI, audit: AuditLog, now: datetime | None = None
) -> dict[str, int]:
    """``auto`` mode: push back files left alone for ``settle_minutes``. Needs a writable client."""
    out = {"promoted": 0, "waiting": 0, "failed": 0}
    if cfg.nas_edits.mode != "auto" or getattr(graph, "read_only", True):
        return out
    now = now or utcnow()
    ready_before = (now - timedelta(minutes=cfg.nas_edits.settle_minutes)).timestamp()
    for row in db.query(
        "SELECT id, nas_mtime FROM catalog WHERE state='archived' AND nas_state='modified' "
        "AND attempts < ?",
        (MAX_AUTO_ATTEMPTS,),
    ):
        if row["nas_mtime"] is None or row["nas_mtime"] > ready_before:
            out["waiting"] += 1  # still being worked on: wait for it to settle
            continue
        try:
            restore(cfg, db, graph, audit, row["id"], use_nas_version=True)
            out["promoted"] += 1
        except Exception as exc:  # noqa: BLE001
            out["failed"] += 1
            db.execute(
                "UPDATE catalog SET attempts=attempts+1, error=? WHERE id=?",
                (f"{type(exc).__name__}: {exc}"[:300], row["id"]),
            )
            if not isinstance(exc, RestoreError):
                log.exception("pushing back catalog #%s failed", row["id"])
    return out
