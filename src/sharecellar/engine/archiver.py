"""The archiving pipeline: one per-file state machine, persisted in SQLite after every step.

    detected -> downloading -> verified -> stored -> deleted -> archived
                                              |          |
                                              |          +- (stub missing? re-created on resume)
                                              +- stays here in ``copy`` mode / until deletions
                                                 are allowed and confirmed

Nothing is removed from SharePoint before the copy is hash-verified, and the delete is
conditional on the ETag we copied (``If-Match``), so a file edited in the meantime survives.
Every step is idempotent: killing the process anywhere and running again continues safely.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import __version__
from ..auditlog import AuditLog
from ..config import AppConfig
from ..db import Database
from ..graph.api import GraphAPI, GraphError, GraphNotFound, GraphPreconditionFailed
from ..quickxorhash import QuickXorHash, quickxor_file
from ..util import iso, map_relative_path, parse_iso, utcnow
from . import approval, planner
from .inventory import Library, ensure_libraries, normalize, sync_library
from .stubs import build_stub, stub_name

log = logging.getLogger("sharecellar.archiver")

MAX_ATTEMPTS = 5
SKIP_RECHECK_DAYS = 7
SIDECAR_SUFFIX = ".scmeta.json"
INTERNAL_DIR = ".sharecellar"  # hidden folder at the archive root: temporary copies, metadata
TMP_DIR = f"{INTERNAL_DIR}/tmp"
DISK_RESERVE = 1024**3


class StopRun(Exception):
    """Graceful, run-wide stop (kill switch, no disk space, error rate, deletion cap).

    ``expected``: asked for or planned (kill switch, cap), so nothing to warn anyone about.
    """

    def __init__(self, message: str, *, expected: bool = False):
        super().__init__(message)
        self.expected = expected


class Skip(Exception):
    def __init__(self, reason: str, detail: str = ""):
        self.reason, self.detail = reason, detail
        super().__init__(reason)


class HashMismatch(Exception):
    pass


@dataclass
class RunStats:
    candidates: int = 0
    archived: int = 0
    errors: int = 0
    skipped: int = 0
    bytes_archived: int = 0
    deletions: int = 0
    processed: int = 0
    notes: list[str] = field(default_factory=list)


class Archiver:
    def __init__(
        self,
        cfg: AppConfig,
        db: Database,
        graph: GraphAPI,
        audit: AuditLog,
        *,
        progress: Callable[[str], None] | None = None,
    ):
        self.cfg, self.db, self.graph, self.audit = cfg, db, graph, audit
        self.progress = progress or (lambda msg: None)
        self.root = Path(cfg.destination.root)
        self.run_id: int | None = None
        self.mode = cfg.effective_mode
        self.stats = RunStats()
        self._fresh: set[int] = set()
        self._libs: dict[int, Library] = {}

    # ================================================================ public
    def run(self, *, trigger: str = "manual", force_items: list[str] | None = None) -> int:
        """Run one archiving pass. ``force_items`` = "archive now" for specific item ids."""
        self.stats = RunStats()
        self._fresh: set[int] = set()  # copies written and verified during this pass
        self.expected_stop = False
        self.run_id = self.db.insert(
            "INSERT INTO runs(started_at, mode, trigger, status) VALUES (?,?,?,'running')",
            (iso(utcnow()), self.mode, trigger),
        )
        status, note = "ok", ""
        self.audit.event("run_started", f"trigger={trigger}", run_id=self.run_id, mode=self.mode)
        try:
            self._check_kill_switch()
            libs = ensure_libraries(self.cfg, self.db, self.graph)
            self._libs = {lib.id: lib for lib in libs}
            for lib in libs:
                self.progress(f"inventaire : {lib.site_url} / {lib.name}")
                sync_library(self.cfg, self.db, self.graph, lib)
            if self.mode == "dry-run":
                self._dry_run(libs)
            else:
                self._live(libs, force_items)
        except StopRun as exc:
            status, note = "stopped", str(exc)
            self.expected_stop = exc.expected
            self.progress(f"arrêté : {exc}")
        except Exception as exc:  # noqa: BLE001
            log.exception("run failed")
            status, note = "failed", f"{type(exc).__name__}: {exc}"[:500]
        finally:
            self.db.execute(
                "UPDATE runs SET finished_at=?, status=?, candidates=?, archived=?, errors=?, "
                "skipped=?, bytes_archived=?, note=? WHERE id=?",
                (iso(utcnow()), status, self.stats.candidates, self.stats.archived,
                 self.stats.errors, self.stats.skipped, self.stats.bytes_archived,
                 note or "; ".join(self.stats.notes) or None, self.run_id),
            )  # fmt: skip
            self.audit.event(
                "run_finished",
                f"status={status} candidates={self.stats.candidates} archived={self.stats.archived} "
                f"skipped={self.stats.skipped} errors={self.stats.errors}"
                + (f" note={note}" if note else ""),
                run_id=self.run_id, mode=self.mode,
            )  # fmt: skip
        return int(self.run_id or 0)

    # ============================================================== dry-run
    def _dry_run(self, libs: list[Library]) -> None:
        for lib in libs:
            for cand in planner.iter_candidates(self.cfg, self.db, lib):
                self.stats.candidates += 1
                key = (lib.drive_id, cand.item_id, cand.etag or "")
                seen = self.db.one(
                    "SELECT 1 FROM detected WHERE drive_id=? AND item_id=? AND etag=?", key
                )
                if seen:
                    continue
                self.db.execute(
                    "INSERT OR IGNORE INTO detected VALUES (?,?,?,?)", (*key, iso(utcnow()))
                )
                self._audit("detected", lib, cand.path, cand.item_id, cand.size, cand.quickxor,
                            cand.modified, cand.rule, detail="simulation : rien n'est copié ni supprimé")  # fmt: skip

    # ================================================================== live
    def _live(self, libs: list[Library], force_items: list[str] | None = None) -> None:
        if force_items:
            self._queue_forced(force_items)
        self._queue_candidates(libs)
        todo = self.db.query(
            "SELECT * FROM catalog WHERE state IN ('detected','downloading','verified','stored',"
            "'deleted') AND attempts < ? ORDER BY "
            "CASE state WHEN 'deleted' THEN 0 WHEN 'stored' THEN 1 WHEN 'verified' THEN 2 "
            "WHEN 'downloading' THEN 3 ELSE 4 END, id",
            (MAX_ATTEMPTS,),
        )
        self.stats.candidates = len(todo)
        for row in todo:
            self._check_kill_switch()
            self._check_error_rate()
            self._process(row["id"])

    def _queue_candidates(self, libs: list[Library]) -> None:
        for lib in libs:
            for cand in planner.iter_candidates(self.cfg, self.db, lib):
                cat = self.db.one(
                    "SELECT * FROM catalog WHERE drive_id=? AND item_id=?",
                    (lib.drive_id, cand.item_id),
                )
                if cat:
                    if cat["state"] != "skipped":
                        continue  # already in flight / archived
                    recent = (utcnow() - (parse_iso(cat["updated_at"]) or utcnow())).days
                    # what is chosen (again) is taken at once, not after the delay
                    if (cat["etag"] == cand.etag and recent < SKIP_RECHECK_DAYS
                            and cat["error"] not in ("outside_selection", "pinned")):  # fmt: skip
                        continue
                    self.db.execute(
                        "UPDATE catalog SET state='detected', attempts=0, error=NULL, etag=?, "
                        "size=?, quickxor=?, modified=?, rule=?, updated_at=? WHERE id=?",
                        (cand.etag, cand.size, cand.quickxor, cand.modified, cand.rule,
                         iso(utcnow()), cat["id"]),
                    )  # fmt: skip
                    continue
                self._insert_catalog(lib, cand.item_id, cand.path, cand.name, cand.size,
                                     cand.quickxor, cand.etag, cand.modified, cand.rule)  # fmt: skip
                self._audit("detected", lib, cand.path, cand.item_id, cand.size, cand.quickxor,
                            cand.modified, cand.rule)  # fmt: skip

    def _queue_forced(self, item_ids: list[str]) -> None:
        for iid in item_ids:
            r = self.db.one("SELECT * FROM items WHERE item_id=? AND is_folder=0", (iid,))
            if not r:
                continue
            lib = self._libs.get(r["library_id"])
            if lib is None:
                continue
            rules = planner.RuleSet.load(self.db, lib.id, lib.lib_cfg)
            if r["is_stub"] or not rules.selected(r["path"]):
                why = "pinned" if rules.pinned_by(r["path"]) else "outside_selection"
                self._audit(f"skipped:{why}", lib, r["path"], iid, r["size"], detail="archivage immédiat refusé (non choisi pour l'archivage)")  # fmt: skip
                continue
            if self.db.one("SELECT 1 FROM catalog WHERE drive_id=? AND item_id=? AND state != 'skipped'", (lib.drive_id, iid)):  # fmt: skip
                continue
            self.db.execute("DELETE FROM catalog WHERE drive_id=? AND item_id=?", (lib.drive_id, iid))  # fmt: skip
            self._insert_catalog(lib, iid, r["path"], r["name"], r["size"], r["quickxor"],
                                 r["etag"], r["modified"], "manual (archive now)")  # fmt: skip

    def _insert_catalog(self, lib, item_id, path, name, size, qx, etag, modified, rule) -> int:
        now = iso(utcnow())
        parent = self.db.one(
            "SELECT parent_id FROM items WHERE drive_id=? AND item_id=?", (lib.drive_id, item_id)
        )
        return self.db.insert(
            "INSERT INTO catalog(drive_id,item_id,library_id,parent_id,orig_path,name,state,size,"
            "quickxor,etag,modified,rule,created_at,updated_at,run_id) "
            "VALUES (?,?,?,?,?,?,'detected',?,?,?,?,?,?,?,?)",
            (lib.drive_id, item_id, lib.id, parent["parent_id"] if parent else None, path, name,
             size, qx, etag, modified, rule, now, now, self.run_id),
        )  # fmt: skip

    # ============================================================ state machine
    def _process(self, cid: int) -> None:
        t0 = time.monotonic()
        row = self._row(cid)
        lib = self._libs.get(row["library_id"])
        if lib is None:
            return
        self.stats.processed += 1
        try:
            while True:
                state = self._row(cid)["state"]
                if state == "detected":
                    self._step_prepare(cid, lib)
                elif state == "downloading":
                    self._step_download(cid, lib)
                elif state == "verified":
                    self._step_store(cid, lib)
                elif state == "stored":
                    current = self._row(cid)
                    found = self._copy_state(current, full=False)
                    if found == "missing":  # erased from the NAS since: copy it again
                        self._copy_again(cid, lib, current, found)
                        continue
                    if not self._deletions_enabled(lib):
                        return  # copy mode / unconfirmed: the verified copy is kept, no delete
                    self._step_delete(cid, lib)
                elif state == "deleted":
                    if not self.cfg.shortcuts_for(lib.site_cfg):
                        self._step_no_stub(cid, lib)
                    elif getattr(self.graph, "read_only", True):
                        return  # the shortcut waits until SharePoint is writable again
                    else:
                        self._step_stub(cid, lib)
                else:
                    break
            r = self._row(cid)
            if r["state"] == "archived":
                self.stats.archived += 1
                self.stats.bytes_archived += int(r["size"] or 0)
        except Skip as s:
            self._discard_part(cid)
            self._set(cid, state="skipped", error=s.reason, part_path=None)
            self.stats.skipped += 1
            self._audit(f"skipped:{s.reason}", lib, row["orig_path"], row["item_id"], row["size"],
                        row["quickxor"], row["modified"], row["rule"], detail=s.detail or None,
                        t0=t0)  # fmt: skip
        except HashMismatch as exc:
            self._discard_part(cid)
            self._bump(cid, str(exc), reset_state="detected")
            self.stats.errors += 1
            self._audit("error", lib, row["orig_path"], row["item_id"], row["size"],
                        detail=f"copie refusée, rien n'est supprimé : {exc}", t0=t0)  # fmt: skip
        except StopRun:
            raise
        except Exception as exc:  # noqa: BLE001
            self._bump(cid, f"{type(exc).__name__}: {exc}")
            self.stats.errors += 1
            log.warning("error on %s: %s", row["orig_path"], exc)
            self._audit("error", lib, row["orig_path"], row["item_id"], row["size"],
                        detail=f"{type(exc).__name__}: {exc}"[:300], t0=t0)  # fmt: skip

    # ---- step 1: re-check the live item, decide, plan destination ------------------
    def _step_prepare(self, cid: int, lib: Library) -> None:
        row = self._row(cid)
        raw = self.graph.get_item(lib.drive_id, row["item_id"])
        if raw is None:
            raise Skip("gone", "l'élément n'existe plus dans SharePoint")
        n = normalize(raw, lib.drive_id, self.cfg.stub.suffix)
        if n["is_folder"] or n["is_stub"]:
            raise Skip("not_a_file")
        if n["checked_out"]:
            raise Skip("checked_out")
        rules = planner.RuleSet.load(self.db, lib.id, lib.lib_cfg)
        if not rules.selected(row["orig_path"]):
            raise Skip("pinned" if rules.pinned_by(row["orig_path"]) else "outside_selection")
        modified = parse_iso(n["modified"])
        retention, rule_txt = planner.effective_retention(self.cfg, lib, rules, row["orig_path"])
        manual = (row["rule"] or "").startswith("manual")
        if not manual and modified and modified >= retention.cutoff(utcnow()):
            raise Skip("modified_since_detection")
        if not n["quickxor"]:
            raise Skip(
                "no_remote_hash",
                "SharePoint n'a renvoyé aucune empreinte quickXorHash ; vérification impossible",
            )
        label_state, label = self.graph.retention_label(lib.drive_id, row["item_id"])
        if label_state == "labeled":
            raise Skip("retention_label", f"étiquette : {label}")
        if label_state == "unknown" and self.cfg.safety.on_label_unreadable == "skip":
            raise Skip("retention_label_unreadable", "étiquette Purview illisible ; exclu par défaut")  # fmt: skip
        # the site folder counts in the length budget: the whole path below the archive root
        budget = self.cfg.destination.max_path_length - len("/".join(lib.archive_parts)) - 1
        inner = map_relative_path(row["orig_path"].split("/"), budget)
        if len(inner) > 1 and inner[0].lower() in self._sibling_folders(lib):
            inner[0] += " (SharePoint)"  # a folder named like another library must not mix with it
        rel = [*lib.archive_parts, *inner]
        self._ensure_space(int(n["size"]))
        part = self.root / TMP_DIR / f"{cid}.part"
        self._set(
            cid, state="downloading", size=n["size"], quickxor=n["quickxor"], etag=n["etag"],
            modified=n["modified"], created=n["created"], dest_rel_path="/".join(rel),
            part_path=str(part), rule=row["rule"] if manual else rule_txt, error=None,
        )  # fmt: skip

    def _sibling_folders(self, lib: Library) -> set[str]:
        """Sub-folders of ``lib``'s folder that belong to other libraries of the same site."""
        n, out = len(lib.archive_parts), set()
        for other in lib.site_cfg.libraries:
            parts = self.cfg.archive_parts(lib.site_cfg, other)
            if len(parts) > n and parts[:n] == lib.archive_parts:
                out.add(parts[n].lower())
        return out

    # ---- step 2: streaming, resumable download + hash verification ------------------
    def _step_download(self, cid: int, lib: Library) -> None:
        row = self._row(cid)
        t0 = time.monotonic()
        raw = self.graph.get_item(lib.drive_id, row["item_id"])
        if raw is None:
            raise Skip("gone", "l'élément a disparu pendant le téléchargement")
        if raw.get("eTag") != row["etag"]:
            self._discard_part(cid)
            self._set(cid, state="detected")  # changed since we looked: start over
            return
        size = int(row["size"])
        part = Path(row["part_path"])
        part.parent.mkdir(parents=True, exist_ok=True)
        have = part.stat().st_size if part.exists() else 0
        if have > size:
            part.unlink()
            have = 0
        hasher = QuickXorHash()
        if have:
            with open(part, "rb") as fh:  # resume: re-hash what is already on disk
                while block := fh.read(4 * 1024 * 1024):
                    hasher.update(block)
        try:
            with open(part, "ab") as out:
                for n, block in enumerate(self.graph.read_range(lib.drive_id, row["item_id"], have, size)):  # fmt: skip
                    out.write(block)
                    hasher.update(block)
                    if n % 32 == 0:
                        self._check_kill_switch()
                out.flush()
                os.fsync(out.fileno())
        except GraphError as exc:
            if exc.status != 416:  # "range not satisfiable": the file is now shorter than announced
                raise
            raise HashMismatch(
                "le fichier a raccourci pendant le téléchargement (réécrit dans SharePoint) ; "
                "nouvel essai au prochain passage"
            ) from exc
        if part.stat().st_size != size:
            raise OSError(f"téléchargement incomplet : {part.stat().st_size} octets sur {size}")
        digest = hasher.b64digest()
        self._audit("copied", lib, row["orig_path"], row["item_id"], size, digest,
                    row["modified"], row["rule"], t0=t0)  # fmt: skip
        if digest != row["quickxor"]:
            raise HashMismatch(f"empreinte différente : attendu {row['quickxor']}, obtenu {digest}")
        self._set(cid, state="verified")
        self._audit("verified", lib, row["orig_path"], row["item_id"], size, digest,
                    row["modified"], row["rule"], detail="taille et empreinte quickXorHash identiques", t0=t0)  # fmt: skip

    # ---- step 3: atomic placement + sidecar metadata --------------------------------
    def _step_store(self, cid: int, lib: Library) -> None:
        row = self._row(cid)
        rel = row["dest_rel_path"].split("/")
        part = Path(row["part_path"]) if row["part_path"] else None
        size = int(row["size"])
        if part and part.exists():
            final = self.root.joinpath(*rel)
            if final.exists() and not self._is_ours(final, row):
                rel[-1] = f"{final.stem} [{row['item_id'][:8]}]{final.suffix}"
                final = self.root.joinpath(*rel)
            final.parent.mkdir(parents=True, exist_ok=True)
            os.replace(part, final)  # atomic: same filesystem (TMP_DIR lives under root)
            self._fresh.add(cid)
        else:
            # Resuming after a crash that happened right after the move: find our file.
            base = self.root.joinpath(*rel)
            alt_rel = [*rel[:-1], f"{base.stem} [{row['item_id'][:8]}]{base.suffix}"]
            for cand_rel in (rel, alt_rel):
                cand = self.root.joinpath(*cand_rel)
                if (
                    cand.is_file()
                    and cand.stat().st_size == size
                    and (
                        self._is_ours(cand, row)
                        or not any(p.exists() for p in self._sidecars(cand_rel))
                    )
                ):
                    rel, final = cand_rel, cand
                    break
            else:
                raise FileNotFoundError("ni la copie temporaire ni le fichier final n'existent")
        mtime = (parse_iso(row["modified"]) or utcnow()).timestamp()
        os.utime(final, (mtime, mtime))
        sidecar = self._sidecar_path(rel)
        sidecar.parent.mkdir(parents=True, exist_ok=True)
        self._write_sidecar(sidecar, row, lib, rel)
        self._set(cid, state="stored", dest_rel_path="/".join(rel),
                  sidecar_rel_path=sidecar.relative_to(self.root).as_posix(), part_path=None)  # fmt: skip

    def _sidecar_path(self, rel: list[str]) -> Path:
        """Where the description of the file at ``rel`` goes (see ``destination.sidecars``)."""
        if self.cfg.destination.sidecars == "beside":
            return self.root.joinpath(*rel[:-1], rel[-1] + SIDECAR_SUFFIX)
        return self.root.joinpath(INTERNAL_DIR, "metadata", *rel[:-1], rel[-1] + ".json")

    def _sidecars(self, rel: list[str]) -> list[Path]:
        """Every place a description could be (the setting may have changed since)."""
        return [self.root.joinpath(*rel[:-1], rel[-1] + SIDECAR_SUFFIX),
                self.root.joinpath(INTERNAL_DIR, "metadata", *rel[:-1], rel[-1] + ".json")]  # fmt: skip

    def _is_ours(self, final: Path, row: Any) -> bool:
        rel = list(final.relative_to(self.root).parts)
        for sc in self._sidecars(rel):
            try:
                meta = json.loads(sc.read_text(encoding="utf-8"))
                return bool(meta["source"]["item_id"] == row["item_id"])
            except (OSError, ValueError, KeyError):
                continue
        return False

    def _write_sidecar(self, sidecar: Path, row: Any, lib: Library, rel: list[str]) -> None:
        item = self.graph.get_item(lib.drive_id, row["item_id"]) or {}
        versions = [
            {
                "id": v.get("id"),
                "modified": v.get("lastModifiedDateTime"),
                "size": v.get("size"),
                "modified_by": ((v.get("lastModifiedBy") or {}).get("user") or {}).get(
                    "displayName"
                ),  # fmt: skip
            }
            for v in self.graph.versions(lib.drive_id, row["item_id"])
        ]
        perms = []
        for p in self.graph.permissions(lib.drive_id, row["item_id"]):
            link = p.get("link") or {}
            granted = p.get("grantedToV2") or p.get("grantedTo") or {}
            perms.append({
                "roles": p.get("roles"),
                "granted_to": (granted.get("user") or granted.get("group") or {}).get("displayName"),
                "link_type": link.get("type"),
                "link_scope": link.get("scope"),  # the sharing URL itself is deliberately NOT stored
            })  # fmt: skip
        _, label = self.graph.retention_label(lib.drive_id, row["item_id"])
        meta = {
            "sharecellar": {
                "sidecar_version": 1,
                "tool_version": __version__,
                "archived_at": iso(utcnow()),
            },  # fmt: skip
            "source": {
                "site_url": lib.site_url,
                "library": lib.name,
                "drive_id": lib.drive_id,
                "item_id": row["item_id"],
                "parent_id": row["parent_id"],
                "path": row["orig_path"],
                "name": row["name"],
                "web_url": item.get("webUrl"),
            },  # fmt: skip
            "file": {
                "size": row["size"],
                "quickxor": row["quickxor"],
                "etag": row["etag"],
                "created": row["created"],
                "modified": row["modified"],
                "created_by": ((item.get("createdBy") or {}).get("user") or {}).get("displayName"),
                "modified_by": ((item.get("lastModifiedBy") or {}).get("user") or {}).get(
                    "displayName"
                ),  # fmt: skip
            },  # fmt: skip
            "rule": row["rule"],
            "retention_label": label,
            "versions": versions,
            "permissions_summary": perms,
            "not_preserved": [
                "le contenu des anciennes versions (seule la liste ci-dessus est conservée)",
                "les liens de partage et liens anonymes",
                "les commentaires, la coédition et les alertes",
            ],
            "archive_path": "/".join(rel),
        }
        tmp = sidecar.with_name(sidecar.name + ".tmp")
        tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, sidecar)

    # ---- the copy must still be there, and intact --------------------------------------
    def _copy_state(self, row: Any, *, full: bool) -> str:
        """``ok``, ``missing`` or ``changed``. ``full`` reads the file and compares its hash."""
        path = self.root / row["dest_rel_path"]
        if not path.is_file():
            return "missing"
        if path.stat().st_size != int(row["size"]):
            return "changed"
        if full and quickxor_file(path) != row["quickxor"]:
            return "changed"
        return "ok"

    def _copy_again(self, cid: int, lib: Library, row: Any, found: str) -> None:
        """Back to the start: the file is downloaded and verified again before anything else.
        A copy that someone changed on the NAS is set aside, never overwritten."""
        path = self.root / row["dest_rel_path"]
        if found == "changed":
            aside = path.with_name(f"{path.stem} (modifié sur le NAS){path.suffix}")
            n = 1
            while aside.exists():
                n += 1
                aside = path.with_name(f"{path.stem} (modifié sur le NAS {n}){path.suffix}")
            os.replace(path, aside)
        self._remove_copy(row)  # its description, and nothing else by now
        why = (
            "copie absente du NAS"
            if found == "missing"
            else "copie modifiée sur le NAS, gardée à côté"
        )
        self._audit("nas_missing" if found == "missing" else "nas_modified", lib, row["orig_path"],
                    row["item_id"], row["size"], detail=why + " ; recopie depuis SharePoint")  # fmt: skip
        self._bump(cid, why, reset_state="detected")

    # ---- step 4: guarded deletion ---------------------------------------------------
    def _step_delete(self, cid: int, lib: Library) -> None:
        row = self._row(cid)
        if self.stats.deletions >= self.cfg.defaults.max_deletions_per_run:
            raise StopRun(f"maximum de suppressions par passage atteint ({self.cfg.defaults.max_deletions_per_run})", expected=True)  # fmt: skip
        t0 = time.monotonic()
        raw = self.graph.get_item(lib.drive_id, row["item_id"])
        if raw is None:  # someone else removed it: our verified copy is simply a backup now
            self._set(cid, state="deleted")
            return
        n = normalize(raw, lib.drive_id, self.cfg.stub.suffix)
        if n["etag"] != row["etag"] or n["quickxor"] != row["quickxor"]:
            return self._abort_modified(cid, lib, row)
        if n["checked_out"]:  # someone is editing it right now: never delete under their hands
            self._remove_copy(row)
            raise Skip(
                "checked_out", "extrait juste avant la suppression ; copie SharePoint conservée"
            )
        self._recheck_rules_before_delete(row, lib, n)
        # The NAS copy may be old (copy mode): read it again before SharePoint loses the original.
        found = self._copy_state(row, full=cid not in self._fresh)
        if found != "ok":
            return self._copy_again(cid, lib, row, found)
        # Final guard, in the class that actually performs the delete.
        if not self.cfg.deletions_allowed or getattr(self.graph, "read_only", True):
            raise StopRun("les suppressions ne sont pas activées")
        try:
            self.graph.delete_item(
                lib.drive_id, row["item_id"], row["etag"],
                permanent=self.cfg.safety.deletion_method == "permanent",
            )  # fmt: skip
        except GraphPreconditionFailed:
            return self._abort_modified(cid, lib, row)
        except GraphNotFound:
            pass
        self.stats.deletions += 1
        self.db.execute("DELETE FROM items WHERE drive_id=? AND item_id=?", (lib.drive_id, row["item_id"]))  # fmt: skip
        self._set(cid, state="deleted")
        self._audit("deleted", lib, row["orig_path"], row["item_id"], row["size"], row["quickxor"],
                    row["modified"], row["rule"], detail="définitive" if self.cfg.safety.deletion_method == "permanent" else "vers la corbeille SharePoint",
                    t0=t0)  # fmt: skip

    def _recheck_rules_before_delete(self, row: Any, lib: Library, n: dict[str, Any]) -> None:
        """A copy may have been made long before the deletion (copy mode, an interrupted run):
        rules can have changed since. Re-apply the decision rules right before deleting."""
        rules = planner.RuleSet.load(self.db, lib.id, lib.lib_cfg)
        reason: tuple[str, str] | None = None
        if not rules.selected(row["orig_path"]):
            why = "pinned" if rules.pinned_by(row["orig_path"]) else "outside_selection"
            reason = (why, "retiré de l'archivage depuis la copie")
        else:
            retention, _ = planner.effective_retention(self.cfg, lib, rules, row["orig_path"])
            modified = parse_iso(n["modified"])
            manual = (row["rule"] or "").startswith("manual")
            if not manual and modified and modified >= retention.cutoff(utcnow()):
                reason = ("no_longer_eligible", "pas assez ancien avec la rétention actuelle")
            else:
                state, label = self.graph.retention_label(lib.drive_id, row["item_id"])
                if state == "labeled":
                    reason = ("retention_label", f"étiquette : {label}")
                elif state == "unknown" and self.cfg.safety.on_label_unreadable == "skip":
                    reason = ("retention_label_unreadable", "étiquette Purview illisible")
        if reason:
            self._remove_copy(row)
            raise Skip(reason[0], f"{reason[1]} ; copie SharePoint conservée")

    def _remove_copy(self, row: Any) -> None:
        for rel in (row["dest_rel_path"], row["sidecar_rel_path"]):
            if rel:
                (self.root / rel).unlink(missing_ok=True)

    def _abort_modified(self, cid: int, lib: Library, row: Any) -> None:
        self._remove_copy(row)
        raise Skip(
            "modified_during_archive", "fichier modifié après la copie ; copie SharePoint conservée"
        )

    # ---- step 5: shortcut (optional) ------------------------------------------------
    def _step_no_stub(self, cid: int, lib: Library) -> None:
        """Shortcuts are turned off: the file is archived, SharePoint keeps nothing in its place."""
        row = self._row(cid)
        self._set(cid, state="archived", stub_item_id=None, stub_name=None, archived_at=iso(utcnow()))  # fmt: skip
        self._audit("no_stub", lib, row["orig_path"], row["item_id"], row["size"],
                    row["quickxor"], row["modified"], row["rule"])  # fmt: skip

    def _step_stub(self, cid: int, lib: Library) -> None:
        row = self._row(cid)
        t0 = time.monotonic()
        name = stub_name(self.cfg, row["name"])
        parent = row["parent_id"]
        if not parent:
            raise RuntimeError("dossier parent inconnu ; impossible de placer le raccourci")
        existing = self.graph.child_by_name(lib.drive_id, parent, name)
        if existing:
            stub_id = existing["id"]
        else:
            content = build_stub(
                self.cfg, rel_parts=row["dest_rel_path"].split("/"), catalog_id=cid,
                item_id=row["item_id"], quickxor=row["quickxor"],
            )  # fmt: skip
            stub_id = self.graph.upload(lib.drive_id, parent, name, content)["id"]
        self._set(cid, state="archived", stub_item_id=stub_id, stub_name=name, archived_at=iso(utcnow()))  # fmt: skip
        self._audit("stub_created", lib, row["orig_path"], row["item_id"], row["size"],
                    row["quickxor"], row["modified"], row["rule"], detail=name, t0=t0)  # fmt: skip

    # ================================================================= helpers
    def _deletions_enabled(self, lib: Library) -> bool:
        return (
            self.cfg.deletions_allowed
            and not getattr(self.graph, "read_only", True)
            and approval.is_confirmed(self.cfg, self.db, lib.site_url, lib.name)
        )

    def _row(self, cid: int):
        return self.db.one("SELECT * FROM catalog WHERE id=?", (cid,))

    def _set(self, cid: int, **fields: Any) -> None:
        fields["updated_at"] = iso(utcnow())
        cols = ", ".join(f"{k}=?" for k in fields)
        self.db.execute(f"UPDATE catalog SET {cols} WHERE id=?", [*fields.values(), cid])  # noqa: S608

    def _bump(self, cid: int, error: str, reset_state: str | None = None) -> None:
        r = self._row(cid)
        attempts = int(r["attempts"]) + 1
        fields: dict[str, Any] = {"attempts": attempts, "error": error[:500]}
        if reset_state:
            fields["state"] = reset_state
        if attempts >= MAX_ATTEMPTS and r["state"] != "deleted":
            # "deleted" stays "deleted": the file is gone from SharePoint, it must remain restorable
            fields["state"] = "failed"
        self._set(cid, **fields)

    def _discard_part(self, cid: int) -> None:
        p = self._row(cid)["part_path"]
        if p:
            Path(p).unlink(missing_ok=True)

    def _ensure_space(self, size: int) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(self.root).free
        if free < size + DISK_RESERVE:
            raise StopRun(
                f"espace libre insuffisant sur le volume d'archive ({free} octets libres)"
            )

    def _check_kill_switch(self) -> None:
        if os.path.exists(self.cfg.safety.kill_switch_file):
            raise StopRun(f"fichier d'arrêt d'urgence présent : {self.cfg.safety.kill_switch_file}", expected=True)  # fmt: skip

    def _check_error_rate(self) -> None:
        s = self.stats
        if s.processed >= self.cfg.safety.error_rate_min_samples and (
            s.errors / s.processed > self.cfg.safety.error_rate_threshold
        ):
            raise StopRun(
                f"taux d'erreurs trop élevé ({s.errors}/{s.processed}) ; passage interrompu"
            )

    def _audit(self, action: str, lib: Library, path: str, item_id: str, size=None, qx=None,
               modified=None, rule=None, detail=None, t0: float | None = None) -> None:  # fmt: skip
        self.audit.write(
            action, run_id=self.run_id, mode=self.mode, site=lib.site_url, library=lib.name,
            path=path, item_id=item_id, size=size, quickxor=qx, modified=modified, rule=rule,
            detail=detail,
            duration_ms=int((time.monotonic() - t0) * 1000) if t0 is not None else None,
        )  # fmt: skip
