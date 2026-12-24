"""Library discovery and incremental inventory built from Graph *delta* queries.

Delta only reports items that *changed*; a file that merely ages never shows up again. So the
inventory is the source of truth for age: the first delta crawl lists everything, later crawls
keep the inventory current, and eligibility is computed locally from ``modified``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from ..config import AppConfig, LibraryConfig, SiteConfig
from ..db import Database
from ..graph.api import GraphAPI, GraphError
from ..util import iso, utcnow

log = logging.getLogger("sharecellar.inventory")


@dataclass
class Library:
    id: int
    site_url: str
    site_name: str
    name: str
    drive_id: str
    site_cfg: SiteConfig
    lib_cfg: LibraryConfig
    parts: tuple[str, ...] = ()  # NAS folder of this library, relative to destination.root

    @property
    def archive_parts(self) -> list[str]:
        return list(self.parts)


def ensure_libraries(
    cfg: AppConfig, db: Database, graph: GraphAPI, *, site_filter: str | None = None
) -> list[Library]:
    """Resolve configured sites/libraries to drive ids (read-only Graph calls)."""
    out: list[Library] = []
    for site in cfg.sites:
        if not site.enabled or (site_filter and site.url.lower() != site_filter.lower()):
            continue
        info = graph.resolve_site(site.url)
        drives = {d["name"].lower(): d for d in graph.list_drives(info["id"])}
        for lib in site.libraries:
            drive = drives.get(lib.name.lower())
            if not drive:
                known = ", ".join(sorted(d["name"] for d in drives.values())) or "aucune"
                raise GraphError(
                    404, "libraryNotFound",
                    f"bibliothèque {lib.name!r} introuvable sur {site.url} (disponibles : {known})",
                )  # fmt: skip
            site_name = info.get("name") or site.url.rsplit("/", 1)[-1]
            db.execute(
                "INSERT INTO libraries(site_url, site_id, site_name, name, drive_id) "
                "VALUES (?,?,?,?,?) ON CONFLICT(site_url, name) DO UPDATE SET "
                "site_id=excluded.site_id, site_name=excluded.site_name, drive_id=excluded.drive_id",
                (site.url, info["id"], site_name, lib.name, drive["id"]),
            )
            row = db.one(
                "SELECT id FROM libraries WHERE site_url=? AND name=?", (site.url, lib.name)
            )
            out.append(Library(row["id"], site.url, site_name, lib.name, drive["id"], site, lib,
                               tuple(cfg.archive_parts(site, lib))))  # fmt: skip
    return out


def _user(obj: dict[str, Any] | None) -> str | None:
    if not obj:
        return None
    u = obj.get("user") or {}
    return u.get("displayName") or u.get("email")


def normalize(raw: dict[str, Any], drive_id: str, stub_suffix: str) -> dict[str, Any]:
    folder = "folder" in raw
    parent = (raw.get("parentReference") or {}).get("id")
    name = raw.get("name") or ""
    return {
        "item_id": raw["id"],
        "drive_id": drive_id,
        "parent_id": parent,
        "name": name,
        "is_folder": 1 if folder else 0,
        "is_root": 1 if "root" in raw else 0,
        "size": int(raw.get("size") or 0),
        "created": raw.get("createdDateTime"),
        "modified": raw.get("lastModifiedDateTime"),
        "quickxor": ((raw.get("file") or {}).get("hashes") or {}).get("quickXorHash"),
        "etag": raw.get("eTag"),
        "web_url": raw.get("webUrl"),
        "created_by": _user(raw.get("createdBy")),
        "modified_by": _user(raw.get("lastModifiedBy")),
        "checked_out": 1 if (raw.get("publication") or {}).get("level") == "checkout" else 0,
        "child_count": (raw.get("folder") or {}).get("childCount"),
        "is_stub": 1 if (not folder and name.lower().endswith(stub_suffix.lower())) else 0,
    }


def sync_library(
    cfg: AppConfig, db: Database, graph: GraphAPI, lib: Library, *, full: bool = False
) -> dict[str, int]:
    """Run (or resume) a delta crawl for one library. Returns counters."""
    row = db.one("SELECT delta_link FROM libraries WHERE id=?", (lib.id,))
    delta_link = None if full else (row["delta_link"] if row else None)
    _anchor_rules(db, lib)  # before anything moves, or is forgotten by a full crawl
    if full:
        db.execute("DELETE FROM items WHERE library_id=?", (lib.id,))
    seen = removed = 0
    final_link: str | None = None
    try:
        pages = graph.delta_pages(lib.drive_id, delta_link)
        for items, link in pages:
            with db.tx() as c:
                for raw in items:
                    if "deleted" in raw:
                        c.execute(
                            "DELETE FROM items WHERE drive_id=? AND item_id=?",
                            (lib.drive_id, raw["id"]),
                        )
                        removed += 1
                        continue
                    n = normalize(raw, lib.drive_id, cfg.stub.suffix)
                    n["library_id"] = lib.id
                    cols = list(n)
                    c.execute(
                        f"INSERT OR REPLACE INTO items ({','.join(cols)}, path) "  # noqa: S608
                        f"VALUES ({','.join('?' * len(cols))}, "
                        "COALESCE((SELECT path FROM items WHERE drive_id=? AND item_id=?), ''))",
                        [*n.values(), lib.drive_id, n["item_id"]],
                    )
                    seen += 1
            if link:
                final_link = link
    except GraphError as exc:
        # A stale delta token (410 Gone) means: crawl again from scratch.
        if exc.status == 410 and not full:
            log.warning("delta token expired for %s, doing a full crawl", lib.name)
            return sync_library(cfg, db, graph, lib, full=True)
        raise
    recompute_paths(db, lib)
    _follow_rules(db, lib)
    quota = {}
    try:
        quota = graph.drive_quota(lib.drive_id)
    except GraphError:
        pass
    db.execute(
        "UPDATE libraries SET delta_link=?, last_sync=?, quota_used=?, quota_total=? WHERE id=?",
        (final_link or delta_link, iso(utcnow()), quota.get("used"), quota.get("total"), lib.id),
    )
    return {"changed": seen, "removed": removed}


def _anchor_rules(db: Database, lib: Library) -> None:
    """Tie each rule to the item its path designates, so that it can follow a rename."""
    db.execute(
        "UPDATE rules SET item_id=(SELECT i.item_id FROM items i WHERE i.library_id=rules.library_id "
        "AND i.path=rules.path) WHERE library_id=? AND item_id IS NULL",
        (lib.id,),
    )


def _follow_rules(db: Database, lib: Library) -> None:
    """A renamed or moved folder keeps the choice and retention that were made for it."""
    db.execute(
        "UPDATE OR REPLACE rules SET path=(SELECT i.path FROM items i WHERE i.library_id=rules.library_id "
        "AND i.item_id=rules.item_id) WHERE library_id=? AND EXISTS (SELECT 1 FROM items i WHERE "
        "i.library_id=rules.library_id AND i.item_id=rules.item_id AND i.path<>rules.path)",
        (lib.id,),
    )


def recompute_paths(db: Database, lib: Library) -> None:
    """Rebuild library-relative paths from parent links (delta omits parentReference.path).

    Done in Python (breadth-first from the root) rather than with a recursive CTE: SQLite plans
    that join with the work queue as the inner loop, which is quadratic on large libraries.
    """
    children: dict[str | None, list[tuple[str, str]]] = {}
    roots: list[str] = []
    for r in db.query(
        "SELECT item_id, parent_id, name, is_root FROM items WHERE library_id=? AND drive_id=?",
        (lib.id, lib.drive_id),
    ):
        if r["is_root"]:
            roots.append(r["item_id"])
        else:
            children.setdefault(r["parent_id"], []).append((r["item_id"], r["name"]))
    paths: list[tuple[str, str, str]] = []
    queue: list[tuple[str, str]] = [(rid, "") for rid in roots]
    while queue:
        parent, parent_path = queue.pop()
        for item_id, name in children.get(parent, ()):
            path = f"{parent_path}/{name}" if parent_path else name
            paths.append((path, lib.drive_id, item_id))
            queue.append((item_id, path))
    with db.tx() as c:
        c.executemany("UPDATE items SET path=? WHERE drive_id=? AND item_id=? AND is_root=0", paths)
