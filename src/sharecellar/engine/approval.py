"""Which libraries a person has authorised deletions for.

An authorisation covers the libraries of the plan that was read, with the retention and the folder
selection they had then. A site or library added later, a shorter retention or a wider selection is
only copied until a new plan is confirmed.
"""

from __future__ import annotations

import json
from typing import Any

from ..config import AppConfig, LibraryConfig, SiteConfig, within
from ..db import Database
from ..util import Retention, utcnow

META_KEY = "deletions_scope"


def library_key(site_url: str, library: str) -> str:
    return f"{site_url.rstrip('/')}|{library}".lower()


def scope_entry(cfg: AppConfig, site: SiteConfig, lib: LibraryConfig) -> Any:
    """What a person reads before authorising: the retention, and the folders if it is limited."""
    retention = str(cfg.retention_for(site, lib))
    return {"retention": retention, "only": list(lib.only)} if lib.only else retention


def scope_of(cfg: AppConfig) -> dict[str, Any]:
    """Every enabled library of the configuration, with what would be authorised for it."""
    return {
        library_key(site.url, lib.name): scope_entry(cfg, site, lib)
        for site in cfg.sites
        if site.enabled
        for lib in site.libraries
    }


def confirmed_scope(db: Database) -> dict[str, Any]:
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
    if isinstance(approved, dict):
        retention, folders = approved["retention"], approved["only"]
    else:
        retention, folders = approved, []  # the whole library was authorised
    selected = found[1].only
    # a narrower selection stays covered; anything outside what was read must be read again
    if folders and not (selected and all(within(f, folders) for f in selected)):
        return False
    now = utcnow()
    # a longer retention stays covered, a shorter one must be read again
    return cfg.retention_for(*found).cutoff(now) <= Retention.parse(retention).cutoff(now)


def unconfirmed(cfg: AppConfig, db: Database, scope: dict[str, Any] | None = None) -> list[str]:
    """Keys of the enabled libraries (or of ``scope``) that may not be deleted from yet."""
    keys = scope_of(cfg) if scope is None else scope
    return [k for k in keys if not is_confirmed(cfg, db, *k.split("|", 1))]
