"""Rules (what to archive, custom retention) and candidate selection. Read-only: touches no remote."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from ..auditlog import SKIP_REASONS
from ..config import AppConfig, LibraryConfig
from ..db import Database
from ..util import GlobSet, Retention, human_size, iso, parse_iso, utcnow
from .inventory import Library


def ancestors(path: str, include_self: bool = True) -> list[str]:
    """'a/b/c.txt' -> ['a/b/c.txt', 'a/b', 'a', ''] (nearest first)."""
    parts = [p for p in path.split("/") if p]
    out = ["/".join(parts[:i]) for i in range(len(parts), 0, -1)]
    if not include_self and out:
        out = out[1:]
    return [*out, ""]


@dataclass
class RuleSet:
    """Rules of one library, resolved by nearest ancestor (inheritance to sub-items).

    What gets archived is a choice per item: ``never`` or ``always``, the nearest one wins. Where
    nobody chose, ``base`` applies (the whole library unless the configuration says otherwise).
    SharePoint ignores case, so choices are matched that way; ``never`` wins over ``always``.
    """

    base: bool = True
    never: dict[str, str] = field(default_factory=dict)  # casefolded path -> path
    always: dict[str, str] = field(default_factory=dict)
    retention: dict[str, str] = field(default_factory=dict)  # path -> duration

    @classmethod
    def load(cls, db: Database, library_id: int | None, lib_cfg: LibraryConfig) -> RuleSet:
        rs = cls(base=not (lib_cfg.only or lib_cfg.opt_in))
        rs.always = {f.casefold(): f for f in lib_cfg.only}
        for r in db.query("SELECT path, kind, value FROM rules WHERE library_id=?", (library_id,)):
            p = r["path"].strip("/")
            if r["kind"] == "retention":
                rs.retention[p] = r["value"]
            else:
                (rs.never if r["kind"] == "never" else rs.always)[p.casefold()] = p
        return rs

    def choice(self, path: str) -> tuple[bool, str | None]:
        """(archived?, the path where that was chosen; None when nobody chose)."""
        for a in ancestors(path):
            key = a.casefold()
            if key in self.never:
                return False, a
            if key in self.always:
                return True, a
        return self.base, None

    def selected(self, path: str) -> bool:
        return self.choice(path)[0]

    def pinned_by(self, path: str) -> str | None:
        """The item that was explicitly left out and covers this path, if any."""
        chosen, where = self.choice(path)
        return None if chosen or where is None else (where or "/")

    def choices(self) -> dict[str, bool]:
        """Every place where the answer is set, root ("") included (casefolded paths)."""
        out = {"": self.base}
        out.update(dict.fromkeys(self.always, True))
        out.update(dict.fromkeys(self.never, False))
        return out

    def retention_for(self, path: str) -> tuple[str, str] | None:
        for a in ancestors(path) if self.retention else ():
            if a in self.retention:
                return a or "/", self.retention[a]
        return None


@dataclass
class Candidate:
    library: Library
    item_id: str
    path: str
    name: str
    size: int
    modified: str
    etag: str | None
    quickxor: str | None
    rule: str  # human-readable: "retention 3y (library default)"
    age_days: int


@dataclass
class PlanResult:
    candidates: list[Candidate] = field(default_factory=list)
    skipped: Counter = field(default_factory=Counter)
    skipped_bytes: Counter = field(default_factory=Counter)
    unchosen: list[tuple[str, int]] = field(default_factory=list)  # old enough, but left out

    @property
    def total_bytes(self) -> int:
        return sum(c.size for c in self.candidates)

    def summary(self) -> str:
        lines = [f"{len(self.candidates)} fichier(s) à archiver, {human_size(self.total_bytes)}"]
        for k, n in sorted(self.skipped.items()):
            why = SKIP_REASONS["fr"].get(k, k)
            lines.append(f"  exclus, {why} : {n} ({human_size(self.skipped_bytes[k])})")
        return "\n".join(lines)


def effective_retention(
    cfg: AppConfig, lib: Library, rules: RuleSet, path: str
) -> tuple[Retention, str]:
    over = rules.retention_for(path)
    if over:
        where, value = over
        return Retention.parse(
            value
        ), f"rétention {Retention.parse(value).label()} (règle sur /{where.strip('/')})"
    r = cfg.retention_for(lib.site_cfg, lib.lib_cfg)
    src = (
        "bibliothèque"
        if lib.lib_cfg.retention
        else ("site" if lib.site_cfg.retention else "défaut")
    )
    return r, f"rétention {r.label()} ({src})"


def iter_candidates(
    cfg: AppConfig,
    db: Database,
    lib: Library,
    *,
    now: datetime | None = None,
    tally: PlanResult | None = None,
    older_than: Retention | None = None,
) -> Iterator[Candidate]:
    """Yield files old enough to archive. Exclusion reasons are counted into ``tally``.

    ``older_than`` replaces every retention rule by one age: a read-only view for the explorer,
    never used by a run.
    """
    now = now or utcnow()
    rules = RuleSet.load(db, lib.id, lib.lib_cfg)
    globs = GlobSet(lib.lib_cfg.exclude)
    already = {
        r["item_id"]
        for r in db.query(
            "SELECT item_id FROM catalog WHERE drive_id=? AND state IN ('archived','restored')",
            (lib.drive_id,),
        )
    }

    restored = {
        r["orig_path"]: parse_iso(r["restored_at"])
        for r in db.query(
            "SELECT orig_path, restored_at FROM catalog WHERE library_id=? AND state='restored'",
            (lib.id,),
        )
    }

    restored_ids = {
        r["restored_item_id"]: parse_iso(r["restored_at"])
        for r in db.query(
            "SELECT restored_item_id, restored_at FROM catalog WHERE library_id=? "
            "AND state='restored' AND restored_item_id IS NOT NULL",
            (lib.id,),
        )
    }

    def skip(reason: str, size: int) -> None:
        if tally is not None:
            tally.skipped[reason] += 1
            tally.skipped_bytes[reason] += size

    where, params = "library_id=? AND is_folder=0 AND is_root=0", [lib.id]
    # Let SQLite drop what no rule could take yet (most of a library). The bound follows the
    # shortest duration in force, with a margin; the exact test below still decides.
    ages = [older_than] if older_than else [cfg.retention_for(lib.site_cfg, lib.lib_cfg)]
    if not older_than:
        ages += [Retention.parse(v) for v in rules.retention.values()]
    bound = max(a.cutoff(now) for a in ages) + timedelta(days=2)
    where += " AND (is_stub=1 OR modified IS NULL OR modified<?)"
    params.append(iso(bound))
    rows = db.query(f"SELECT * FROM items WHERE {where} ORDER BY modified ASC, item_id ASC", params)
    for r in rows:
        size, path = int(r["size"] or 0), r["path"]
        if r["item_id"] in already:
            continue
        if r["is_stub"]:
            skip("stub", size)
            continue
        modified = parse_iso(r["modified"])
        if modified is None:
            skip("no_modified_date", size)
            continue
        retention, rule_txt = effective_retention(cfg, lib, rules, path)
        limit = (older_than or retention).cutoff(now)
        if modified >= limit:
            continue  # simply too recent: not worth reporting
        ra = restored_ids.get(r["item_id"]) or restored.get(path)
        if ra is not None and ra >= limit:
            continue  # restored on purpose: the retention clock restarts at the restore date
        if not rules.selected(path):
            skip("pinned" if rules.pinned_by(path) else "outside_selection", size)
            if tally is not None and not globs.match(path):
                tally.unchosen.append((path, size))  # what choosing it would add
            continue
        if r["checked_out"]:
            skip("checked_out", size)
            continue
        g = globs.match(path)
        if g:
            skip("excluded_glob", size)
            continue
        if size < cfg.defaults.min_size_bytes:
            skip("below_min_size", size)
            continue
        if size > cfg.defaults.max_file_size_gb * 1024**3:
            skip("above_max_size", size)
            continue
        yield Candidate(
            library=lib,
            item_id=r["item_id"],
            path=path,
            name=r["name"],
            size=size,
            modified=r["modified"],
            etag=r["etag"],
            quickxor=r["quickxor"],
            rule=rule_txt,
            age_days=(now - modified).days,
        )


def build_plan(
    cfg: AppConfig, db: Database, libs: list[Library], *, now: datetime | None = None
) -> PlanResult:
    plan = PlanResult()
    for lib in libs:
        plan.candidates.extend(iter_candidates(cfg, db, lib, now=now, tally=plan))
    return plan


def plan_digest(plan: PlanResult) -> str:
    import hashlib

    h = hashlib.sha256()
    for c in sorted(plan.candidates, key=lambda c: (c.library.id, c.item_id)):
        h.update(f"{c.library.drive_id}|{c.item_id}|{c.etag}\n".encode())
    return h.hexdigest()[:16]


def item_status(
    cfg: AppConfig, db: Database, lib: Library, rules: RuleSet, row: Any, now: datetime
) -> dict[str, Any]:
    """Status of one inventory row for the UI: active / archivable / off / archived / stub."""
    path = row["path"]
    if row["is_stub"]:
        c = db.one("SELECT id, size FROM catalog WHERE stub_item_id=?", (row["item_id"],))
        return (
            {"status": "archived", "catalog_id": c["id"], "archived_size": c["size"]}
            if c
            else {"status": "stub"}
        )
    cat = db.one(
        "SELECT state FROM catalog WHERE drive_id=? AND item_id=?", (lib.drive_id, row["item_id"])
    )
    if cat and cat["state"] == "archived":
        return {"status": "archived"}
    if not rules.selected(path):
        return {"status": "off", "pinned_by": rules.pinned_by(path)}
    if row["is_folder"]:
        return {"status": "active"}
    modified = parse_iso(row["modified"])
    retention, rule_txt = effective_retention(cfg, lib, rules, path)
    if modified is None:
        return {"status": "active"}
    due = _add(modified, retention)
    if modified < retention.cutoff(now):
        return {"status": "archivable", "due": due.date().isoformat(), "rule": rule_txt}
    return {"status": "active", "due": due.date().isoformat(), "rule": rule_txt}


def _add(dt: datetime, r: Retention) -> datetime:
    """dt + retention (inverse of Retention.cutoff, used only to show a due date)."""
    import calendar
    from datetime import timedelta

    total = dt.year * 12 + (dt.month - 1) + r.years * 12 + r.months
    year, month = divmod(total, 12)
    month += 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day) + timedelta(days=r.days)
