"""Which libraries a person has authorised deletions for.

An authorisation covers the libraries of the plan that was read, with the retention they had then.
A site or library added later, or a shorter retention, is only copied until a new plan is confirmed.
"""

from __future__ import annotations

import json

from ..config import AppConfig
from ..db import Database
from ..util import Retention, utcnow

META_KEY = "deletions_scope"


def library_key(site_url: str, library: str) -> str:
    return f"{site_url.rstrip('/')}|{library}".lower()


def scope_of(cfg: AppConfig) -> dict[str, str]:
    """Every enabled library of the configuration, with its effective retention."""
    return {
        library_key(site.url, lib.name): str(cfg.retention_for(site, lib))
        for site in cfg.sites
        if site.enabled
        for lib in site.libraries
    }


def confirmed_scope(db: Database) -> dict[str, str]:
    if db.get_meta("deletions_confirmed") != "1":
        return {}
    try:
        return dict(json.loads(db.get_meta(META_KEY) or "{}"))
    except ValueError:
        return {}


def is_confirmed(cfg: AppConfig, db: Database, site_url: str, library: str) -> bool:
    approved = confirmed_scope(db).get(library_key(site_url, library))
    found = cfg.find_library(site_url, library)
    if approved is None or found is None:
        return False
    now = utcnow()
    # a longer retention stays covered, a shorter one must be read again
    return cfg.retention_for(*found).cutoff(now) <= Retention.parse(approved).cutoff(now)


def unconfirmed(cfg: AppConfig, db: Database, scope: dict[str, str] | None = None) -> list[str]:
    """Keys of the enabled libraries (or of ``scope``) that may not be deleted from yet."""
    keys = scope_of(cfg) if scope is None else scope
    return [k for k in keys if not is_confirmed(cfg, db, *k.split("|", 1))]
