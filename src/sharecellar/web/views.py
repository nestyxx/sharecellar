"""Results that need a walk of a whole library, kept in memory until something changes.

On a real site (180 000 items) this walk takes several seconds: far too long to redo on every
click. Each result remembers what it was computed from and is rebuilt as soon as that differs:
the database counts every change of the inventory, the rules and the catalogue, whichever
process made it (web, scheduled run or command line). Runs never read these views.
"""

from __future__ import annotations

import logging
import threading
from collections import Counter, OrderedDict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from ..engine import planner
from ..engine.inventory import Library
from ..service import Service
from ..util import Retention, utcnow

log = logging.getLogger("sharecellar.web")

_KEPT = 8  # results held at once (a library and an age each)

Folders = dict[str, list[int]]  # folder path -> [files, bytes], sub-folders included


def by_folder(files: Iterable[tuple[str, int]]) -> Folders:
    direct: Folders = {}
    for path, size in files:
        t = direct.setdefault(path.rpartition("/")[0], [0, 0])
        t[0] += 1
        t[1] += size
    total: Folders = {}
    for folder, (n, size) in direct.items():
        while folder:
            t = total.setdefault(folder, [0, 0])
            t[0] += n
            t[1] += size
            folder = folder.rpartition("/")[0]
    return total


@dataclass
class Old:
    """What is old enough in one library: by the configured rules, or by a chosen age."""

    candidates: list[planner.Candidate]  # oldest first
    skipped: Counter = field(default_factory=Counter)
    skipped_bytes: Counter = field(default_factory=Counter)
    total_bytes: int = 0
    folders: Folders = field(default_factory=dict)
    ids: frozenset[str] = frozenset()
    potential: Folders = field(default_factory=dict)  # old enough but not chosen
    potential_files: int = 0
    potential_bytes: int = 0


class Views:
    def __init__(self, svc: Service) -> None:
        self.svc = svc
        self._lock = threading.RLock()  # one walk at a time: a second click waits for the first
        self._kept: OrderedDict[tuple[Any, ...], tuple[Any, Any]] = OrderedDict()

    def _stamp(self, lib: Library) -> tuple[Any, ...]:
        cfg = self.svc.cfg
        return (
            self.svc.db.get_meta("gen"),
            utcnow().strftime("%Y-%m-%dT%H"),  # files get old as time passes
            str(cfg.retention_for(lib.site_cfg, lib.lib_cfg)),
            tuple(lib.lib_cfg.exclude),
            tuple(lib.lib_cfg.only),
            lib.lib_cfg.opt_in,
            cfg.defaults.min_size_bytes,
            cfg.defaults.max_file_size_gb,
        )

    def _get(self, key: tuple[Any, ...], stamp: Any, build: Callable[[], Any]) -> Any:
        with self._lock:
            hit = self._kept.get(key)
            if hit and hit[0] == stamp:
                self._kept.move_to_end(key)
                return hit[1]
            value = build()
            self._kept[key] = (stamp, value)
            self._kept.move_to_end(key)
            while len(self._kept) > _KEPT:
                self._kept.popitem(last=False)
            return value

    def old(self, lib: Library, years: int = 0) -> Old:
        def build() -> Old:
            tally = planner.PlanResult()
            age = Retention(years=years) if years else None
            found = list(
                planner.iter_candidates(self.svc.cfg, self.svc.db, lib, tally=tally, older_than=age)
            )
            return Old(
                candidates=found,
                skipped=tally.skipped,
                skipped_bytes=tally.skipped_bytes,
                total_bytes=sum(c.size for c in found),
                folders=by_folder((c.path, c.size) for c in found),
                ids=frozenset(c.item_id for c in found),
                potential=by_folder(tally.unchosen),
                potential_files=len(tally.unchosen),
                potential_bytes=sum(size for _, size in tally.unchosen),
            )

        return self._get(("old", lib.id, years), self._stamp(lib), build)

    def totals(self, lib: Library) -> Folders:
        """All files per folder, whatever their age."""

        def build() -> Folders:
            rows = self.svc.db.query(
                "SELECT path, size FROM items WHERE library_id=? AND is_folder=0", (lib.id,)
            )
            return by_folder((r["path"], int(r["size"] or 0)) for r in rows)

        return self._get(("totals", lib.id), self.svc.db.get_meta("gen"), build)

    def plan(self) -> tuple[planner.PlanResult, str]:
        """Same content as ``Service.plan``, put together from the per-library results."""
        libs = [lib for lib in self.svc.configured_libraries() if lib.site_cfg.enabled]

        def build() -> tuple[planner.PlanResult, str]:
            result = planner.PlanResult()
            for lib in libs:
                old = self.old(lib)
                result.candidates.extend(old.candidates)
                result.skipped.update(old.skipped)
                result.skipped_bytes.update(old.skipped_bytes)
            return result, self.svc.record_plan(result, libs)

        return self._get(("plan",), tuple((lib.id, self._stamp(lib)) for lib in libs), build)

    def warm_up(self) -> None:
        """Compute what the first click would need."""
        for lib in self.svc.configured_libraries():
            self.old(lib)
            self.totals(lib)
        self.plan()

    def keep_warm(self, stop: threading.Event, every: float = 20.0) -> None:
        """Background loop: recompute once changes have settled, so that clicks never wait."""
        seen = ready = None
        while True:
            try:
                gen = self.svc.db.get_meta("gen")
                if gen == seen and gen != ready:  # nothing moved since the last look
                    self.warm_up()
                    ready = gen
                seen = gen
            except Exception:  # a view must never take the server down
                log.exception("could not prepare the views")
            if stop.wait(every):
                return
