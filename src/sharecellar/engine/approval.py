"""Which libraries a person has authorised deletions for.

An authorisation covers the libraries of the plan that was read, with the retention and the choice
of folders they had then. A site or library added later, a shorter retention, or anything chosen
since (in the explorer or in the configuration) is only copied until a new plan is confirmed.
"""

from __future__ import annotations

import json
from typing import Any

from ..config import AppConfig, LibraryConfig, SiteConfig
from ..db import Database
from ..util import Retention, utcnow
from .planner import RuleSet, ancestors

META_KEY = "deletions_scope"


def library_key(site_url: str, library: str) -> str:
    return f"{site_url.rstrip('/')}|{library}".lower()


def _library_id(db: Database, site_url: str, library: str) -> int | None:
    row = db.one(
        "SELECT id FROM libraries WHERE lower(site_url)=? AND lower(name)=?",
        (site_url.rstrip("/").lower(), library.lower()),
    )
    return row["id"] if row else None


def scope_entry(cfg: AppConfig, db: Database, site: SiteConfig, lib: LibraryConfig) -> Any:
    """What a person reads before authorising: the retention, and the choices unless it is all."""
    retention = str(cfg.retention_for(site, lib))
    lib_id = _library_id(db, site.url, lib.name)
    choices = RuleSet.load(db, lib_id, lib).choices()
    if all(choices.values()):
        return retention
    ids = {
        r["path"].strip("/").casefold(): r["item_id"]
        for r in db.query("SELECT path, item_id FROM rules WHERE library_id=?", (lib_id,))
    }
    return {
        "retention": retention,
        "choices": [[path, on, ids.get(path)] for path, on in sorted(choices.items())],
    }


def scope_of(cfg: AppConfig) -> list[str]:
    """Keys of every enabled library of the configuration."""
    return [
        library_key(site.url, lib.name)
        for site in cfg.sites
        if site.enabled
        for lib in site.libraries
    ]


def confirmed_scope(db: Database) -> dict[str, Any]:
    if db.get_meta("deletions_confirmed") != "1":
        return {}
    try:
        return dict(json.loads(db.get_meta(META_KEY) or "{}"))
    except ValueError:
        return {}


def _authorised_choices(db: Database, lib_id: int | None, approved: Any) -> dict[str, bool]:
    if not isinstance(approved, dict):
        return {"": True}  # the whole library was authorised
    if "choices" not in approved:  # written by 0.7.0: a list of folders
        return {"": False, **{f.casefold(): True for f in approved["only"]}}
    now = {
        r["item_id"]: r["path"].strip("/").casefold()
        for r in db.query(
            "SELECT item_id, path FROM rules WHERE library_id=? AND item_id IS NOT NULL", (lib_id,)
        )
    }
    # an item renamed since the authorisation is still the same item
    return {now.get(item_id, path): on for path, on, item_id in approved["choices"]}


def _answer(choices: dict[str, bool], path: str) -> bool:
    return next(choices[a] for a in ancestors(path) if a in choices)


def is_confirmed(cfg: AppConfig, db: Database, site_url: str, library: str) -> bool:
    approved = confirmed_scope(db).get(library_key(site_url, library))
    found = cfg.find_library(site_url, library)
    if approved is None or found is None:
        return False
    lib_id = _library_id(db, site_url, library)
    then = _authorised_choices(db, lib_id, approved)
    current = RuleSet.load(db, lib_id, found[1]).choices()
    # leaving things out stays covered; anything chosen beyond what was read must be read again.
    # Both answers only change at these places, so comparing them there is comparing them everywhere.
    if any(_answer(current, p) and not _answer(then, p) for p in {*current, *then}):
        return False
    retention = approved["retention"] if isinstance(approved, dict) else approved
    now = utcnow()
    # a longer retention stays covered, a shorter one must be read again
    return cfg.retention_for(*found).cutoff(now) <= Retention.parse(retention).cutoff(now)


def unconfirmed(cfg: AppConfig, db: Database, keys: Any = None) -> list[str]:
    """Keys of the enabled libraries (or of ``keys``) that may not be deleted from yet."""
    keys = scope_of(cfg) if keys is None else keys
    return [k for k in keys if not is_confirmed(cfg, db, *k.split("|", 1))]
