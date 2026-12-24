"""What must be noticed without reading the logs: the last failure, the certificate's expiry."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography import x509

from .config import AppConfig
from .db import Database
from .util import iso, utcnow

log = logging.getLogger("sharecellar.incidents")

ERROR_KEY = "last_error"  # meta key: the last crash that left no line in the runs table
CERT_WARNING_DAYS = 60
RESOLVED_SHOWN_DAYS = 30


def stored_error(db: Database) -> dict[str, Any] | None:
    raw = db.get_meta(ERROR_KEY)
    return json.loads(raw) if raw else None


def record_error(db: Database, kind: str, message: str) -> None:
    """``kind`` is « run » (a run could not start) or « inventory »."""
    entry = {"kind": kind, "at": iso(utcnow()), "message": message[:500]}
    db.set_meta(ERROR_KEY, json.dumps(entry))


def resolve_inventory_error(db: Database) -> None:
    entry = stored_error(db)
    if entry and entry["kind"] == "inventory" and not entry.get("resolved_at"):
        db.set_meta(ERROR_KEY, json.dumps({**entry, "resolved_at": iso(utcnow())}))


def last_failure(db: Database, now: datetime | None = None) -> dict[str, Any] | None:
    """The latest run that failed or stopped early, or crash outside a run.

    A failure that nothing has made up for yet wins over a more recent one that is behind us.
    One that is behind us (a later run succeeded) is only mentioned for a month.
    """
    found: list[dict[str, Any]] = []
    run = db.one(
        "SELECT id, started_at, finished_at, status, note FROM runs "
        "WHERE status IN ('failed','stopped') ORDER BY id DESC LIMIT 1"
    )
    if run:
        later = db.one("SELECT 1 FROM runs WHERE status='ok' AND id>? LIMIT 1", (run["id"],))
        found.append(
            {
                "kind": run["status"],
                "run_id": run["id"],
                "at": run["finished_at"] or run["started_at"],
                "message": run["note"] or "",
                "resolved": later is not None,
            }
        )
    error = stored_error(db)
    if error:
        later = db.one("SELECT 1 FROM runs WHERE status='ok' AND started_at>=? LIMIT 1", (error["at"],))  # fmt: skip
        found.append(
            {
                "kind": "not_started" if error["kind"] == "run" else "inventory",
                "run_id": None,
                "at": error["at"],
                "message": error["message"],
                "resolved": bool(error.get("resolved_at")) or later is not None,
            }
        )
    open_ones = [f for f in found if not f["resolved"]]
    limit = iso((now or utcnow()) - timedelta(days=RESOLVED_SHOWN_DAYS))
    shown = open_ones or [f for f in found if f["at"] >= limit]
    return max(shown, key=lambda f: f["at"]) if shown else None


def certificate_status(cfg: AppConfig, now: datetime | None = None) -> dict[str, Any] | None:
    """Expiry of the Entra certificate. ``None`` with a client secret: its date is not readable."""
    if cfg.auth is None or cfg.auth.type != "certificate":  # None: not connected yet
        return None
    path = cfg.auth.cert_path or ""
    try:
        cert = x509.load_pem_x509_certificate(Path(path).read_bytes())
    except (OSError, ValueError):
        log.warning("certificat illisible : %s", path)
        return {"readable": False, "path": path, "warn": True}
    expires = cert.not_valid_after_utc
    left = expires - (now or utcnow())
    return {
        "readable": True,
        "expires": iso(expires),
        "expired": left <= timedelta(0),
        "days_left": max(left.days, 0),
        "warn": left < timedelta(days=CERT_WARNING_DAYS),
    }
