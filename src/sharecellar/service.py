"""Application context shared by the CLI and the web UI: DB, audit log, Graph, scheduler, jobs."""

from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from croniter import croniter

from . import identity, incidents
from .alerts import Alerts
from .auditlog import MODES, AuditLog
from .config import (
    MANAGED_KEYS,
    AppConfig,
    ConfigError,
    build_config,
    effective_raw,
    load_raw,
    read_settings,
    write_settings,
)
from .db import Database
from .engine import approval, nasedits, planner
from .engine.archiver import Archiver
from .engine.inventory import Library, ensure_libraries, sync_library
from .engine.restore import RestoreError, restore
from .graph.api import GraphAPI
from .runlock import RunLock
from .util import iso, local_now, utcnow

log = logging.getLogger("sharecellar.service")


def real_graph(cfg: AppConfig) -> GraphAPI:
    from .graph.auth import TokenProvider
    from .graph.client import GraphClient

    return GraphClient(
        cfg.graph_base_url,
        TokenProvider(cfg).token,
        read_only=not cfg.deletions_allowed,  # SharePoint is writable ONLY in gated live mode
        max_retries=cfg.limits.max_retries,
        timeout=cfg.limits.request_timeout_s,
        download_chunk=cfg.limits.download_chunk_mb * 1024 * 1024,
    )


def real_token(cfg: AppConfig) -> str:
    from .graph.auth import TokenProvider

    return TokenProvider(cfg).token()


class Service:
    def __init__(
        self,
        cfg: AppConfig,
        *,
        db: Database | None = None,
        audit: AuditLog | None = None,
        graph_factory: Callable[[AppConfig], GraphAPI] = real_graph,
        token_factory: Callable[[AppConfig], str] = real_token,
        config_path: str | Path | None = None,
    ):
        self.cfg = cfg
        self.config_path = Path(config_path) if config_path else None
        data = Path(cfg.data_dir)
        self.db = db or Database(data / "state.db")
        self.audit = audit or AuditLog(cfg.journal_path, len(cfg.sites) > 1)
        self._graph_factory = graph_factory
        self.token_factory = token_factory
        self._graph: GraphAPI | None = None
        self.run_lock = RunLock(data / "run.lock")
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self.last_nas_scan: dict[str, int] | None = None
        self.alerts = Alerts(cfg, self.db)

    # ----------------------------------------------------------------- errors
    @property
    def last_error(self) -> str | None:
        entry = incidents.stored_error(self.db)
        return entry["message"] if entry else None

    def record_error(self, kind: str, exc: Exception) -> None:
        """A crash outside a run leaves no line in the runs table: keep it, restarts included."""
        try:
            incidents.record_error(self.db, kind, f"{type(exc).__name__}: {exc}")
        except Exception:  # noqa: BLE001 - never hide the original error
            log.exception("could not record the error")

    # --------------------------------------------------------- web-managed settings
    def settings_source(self) -> str:
        return "web" if read_settings(self.cfg.data_dir) else "file"

    def update_settings(self, changes: dict[str, Any], who: str) -> AppConfig:
        """Validate and save settings changed from the web UI, then apply them without a restart.

        ``changes`` holds managed keys only (see ``MANAGED_KEYS``). The first save seeds the overlay
        from the running configuration, so nothing is lost; later saves update it.
        """
        if self.config_path is None:
            raise ConfigError(
                "cette instance a été démarrée sans chemin de fichier de configuration"
            )
        overlay = read_settings(self.cfg.data_dir)
        if not overlay:
            overlay = {
                "sites": [
                    site.model_dump(exclude_none=True, mode="json") for site in self.cfg.sites
                ],
                "defaults": {
                    "retention": self.cfg.defaults.retention,
                    "schedule": self.cfg.defaults.schedule,
                },
                "nas_edits": self.cfg.nas_edits.model_dump(),
                "destination": {"unc_prefix": self.cfg.destination.unc_prefix},
            }
        for key, value in changes.items():
            if key not in MANAGED_KEYS:
                raise ConfigError(f"{key!r} ne peut pas être modifié depuis l'interface web")
            if isinstance(value, dict) and isinstance(overlay.get(key), dict):
                overlay[key] = {**overlay[key], **value}
            else:
                overlay[key] = value
        new = build_config(effective_raw(load_raw(self.config_path), overlay), "settings")
        if not croniter.is_valid(new.defaults.schedule):
            raise ConfigError(f"expression cron invalide : {new.defaults.schedule!r}")
        self.keep_archived_in_place(new)
        write_settings(self.cfg.data_dir, {k: overlay[k] for k in MANAGED_KEYS if k in overlay})
        self.apply_config(new)
        self.audit.event(
            "config_changed", ", ".join(sorted(changes)), actor=who, mode=self.cfg.effective_mode
        )
        return new

    def keep_archived_in_place(self, new: AppConfig) -> None:
        """A library that already has archived files can neither be removed nor change NAS folder."""
        rows = self.db.query(
            "SELECT l.site_url, l.name, count(*) n FROM catalog c JOIN libraries l ON l.id=c.library_id "
            "WHERE c.state IN ('verified','stored','deleted','archived') GROUP BY l.id"
        )
        for r in rows:
            old = self.cfg.find_library(r["site_url"], r["name"])
            if not old:
                continue
            what = f"{r['n']} fichier(s) de « {r['name']} » ({r['site_url']}) sont déjà archivés"
            now = new.find_library(r["site_url"], r["name"])
            if not now:
                raise ConfigError(
                    f"{what} : la retirer les rendrait orphelins. Mettez plutôt le site en pause."
                )
            before = "/".join(self.cfg.archive_parts(*old))
            if "/".join(new.archive_parts(*now)) != before:
                raise ConfigError(f"{what} dans /{before} : ce dossier ne peut plus être changé.")

    def apply_config(self, new: AppConfig) -> None:
        """Swap the running configuration in place (the web layer and the scheduler share the object)."""
        could_delete = self.cfg.deletions_allowed
        before = (self.cfg.tenant_id, self.cfg.client_id, self.cfg.auth)
        for name in AppConfig.model_fields:
            setattr(self.cfg, name, getattr(new, name))
        self.audit.multi_site = len(self.cfg.sites) > 1
        same_identity = before == (self.cfg.tenant_id, self.cfg.client_id, self.cfg.auth)
        if self.cfg.deletions_allowed != could_delete or not same_identity:
            self._graph = None  # its read-only guard follows the mode: build it again

    def adopt_identity(self, tenant_id: str, client_id: str, cert_id: str, who: str) -> None:
        """Put in use a connection Microsoft has just accepted (first set-up or new certificate).

        A first connection always starts in simulation with nothing authorised, and this is done
        before the connection exists on disk: a crash in between cannot leave a live instance.
        """
        if self.config_path is None:
            raise ConfigError(
                "cette instance a été démarrée sans chemin de fichier de configuration"
            )
        first = not self.cfg.configured
        if first:
            if self.cfg.defaults.mode != "dry-run" or self.cfg.safety.allow_deletions:
                self.update_settings(
                    {"defaults": {"mode": "dry-run"}, "safety": {"allow_deletions": False}}, who
                )
            self.revoke_deletions(who)
        identity.activate(self.cfg.data_dir, tenant_id, client_id, cert_id)
        raw = effective_raw(load_raw(self.config_path), read_settings(self.cfg.data_dir))
        self.apply_config(build_config(raw, "identity"))
        self.audit.event(
            "identity_connected" if first else "certificate_renewed",
            f"tenant {tenant_id}, application {client_id}, certificat {cert_id}",
            actor=who,
            mode=self.cfg.effective_mode,
        )
        if first and self.cfg.sites:
            self.sync_in_background()

    def change_mode(self, mode: str, deletion_method: str, max_deletions: int, who: str) -> None:
        """Mode and deletion settings chosen in the web UI. Going live, or switching to permanent
        deletion, cancels the earlier authorisation: the plan must be read again."""
        if self.cfg.forced_dry_run and mode != "dry-run":
            raise ConfigError(
                "la simulation est imposée par le conteneur (SHARECELLAR_FORCE_DRY_RUN) : retirez cette "
                "variable du fichier compose pour pouvoir changer de mode"
            )
        before, method = self.cfg.effective_mode, self.cfg.safety.deletion_method
        self.update_settings(
            {
                "defaults": {"mode": mode, "max_deletions_per_run": max_deletions},
                "safety": {"allow_deletions": mode == "live", "deletion_method": deletion_method},
            },
            who,
        )
        stricter = before != "live" or (deletion_method == "permanent" != method)
        if mode == "live" and stricter:
            self.revoke_deletions(who)
        how = "définitive" if deletion_method == "permanent" else "vers la corbeille"
        self.audit.event(
            "mode_changed",
            f"{MODES[before]} → {MODES[mode]} ; suppression {how} ; plafond {max_deletions} par passage",
            actor=who,
            mode=self.cfg.effective_mode,
        )

    # ------------------------------------------------------------------ graph
    @property
    def graph(self) -> GraphAPI:
        if self._graph is None:
            self._graph = self._graph_factory(self.cfg)
        return self._graph

    def libraries(self) -> list[Library]:
        return ensure_libraries(self.cfg, self.db, self.graph)

    # ------------------------------------------------------------------- runs
    def run_now(self, trigger: str = "manual", force_items: list[str] | None = None,
                progress: Callable[[str], None] | None = None) -> int | None:  # fmt: skip
        if not self.run_lock.acquire(blocking=False):
            return None  # a run is already in progress
        interrupted: list[int] = []
        try:
            try:
                interrupted = self._close_interrupted()
                archiver = Archiver(self.cfg, self.db, self.graph, self.audit, progress=progress)
                run_id = archiver.run(trigger=trigger, force_items=force_items)
            finally:
                self.run_lock.release()
        except Exception as exc:  # e.g. a missing certificate: no run was even opened
            self.record_error("run", exc)
            self.alerts.could_not_run("run", f"{type(exc).__name__}: {exc}")
            raise
        # messages are sent once the lock is free: a slow mail server never blocks the next run
        self.alerts.interrupted(interrupted)
        self.alerts.run_finished(run_id, expected_stop=archiver.expected_stop)
        return run_id

    def _close_interrupted(self) -> list[int]:
        """A run the process did not live to finish stays « running » for good. Call with the lock
        held: whatever is still marked so then is dead."""
        ids = [r["id"] for r in self.db.query("SELECT id FROM runs WHERE status='running'")]
        for run_id in ids:
            note = "interrompu : ShareCellar s'est arrêté ou a redémarré pendant ce passage"
            self.db.execute(
                "UPDATE runs SET status='failed', finished_at=?, note=? WHERE id=?",
                (iso(utcnow()), note, run_id),
            )
            self.audit.event("run_interrupted", note, run_id=run_id, mode=self.cfg.effective_mode)
        return ids

    def sync_only(self, progress: Callable[[str], None] | None = None) -> list[Library]:
        try:
            with self.run_lock:
                libs = self.libraries()
                for lib in libs:
                    if progress:
                        progress(f"inventaire : {lib.site_url} / {lib.name}")
                    sync_library(self.cfg, self.db, self.graph, lib)
                incidents.resolve_inventory_error(self.db)
                return libs
        except Exception as exc:
            self.record_error("inventory", exc)
            self.alerts.could_not_run("inventory", f"{type(exc).__name__}: {exc}")
            raise

    def sync_in_background(self) -> None:
        """Read the inventory of newly added sites without making the person ask for it."""
        if not self.cfg.configured:
            return

        def work() -> None:
            try:
                self.sync_only()
            except Exception:  # noqa: BLE001 - sync_only has recorded it
                log.exception("inventory after a settings change failed")

        threading.Thread(target=work, name="sharecellar-inventory", daemon=True).start()

    def plan(self, libs: list[Library] | None = None) -> tuple[planner.PlanResult, str]:
        libs = libs or [lib for lib in self.configured_libraries() if lib.site_cfg.enabled]
        result = planner.build_plan(self.cfg, self.db, libs)
        return result, self.record_plan(result, libs)

    def record_plan(self, result: planner.PlanResult, libs: list[Library]) -> str:
        """Remember what was shown, so that a confirmation can refer to it."""
        pid = planner.plan_digest(result)
        self.db.execute(
            "INSERT OR IGNORE INTO plans(id, created_at, candidates, total_bytes) VALUES (?,?,?,?)",
            (pid, iso(utcnow()), len(result.candidates), result.total_bytes),
        )
        scope = {
            approval.library_key(lib.site_url, lib.name): approval.scope_entry(
                self.cfg, self.db, lib.site_cfg, lib.lib_cfg
            )
            for lib in libs
        }
        self.db.execute("UPDATE plans SET scope=? WHERE id=?", (json.dumps(scope), pid))
        return pid

    def _lib_from_db(self, r: Any) -> Library:
        found = self.cfg.find_library(r["site_url"], r["name"])
        if not found:
            raise RuntimeError(f"la bibliothèque {r['name']} ne figure plus dans la configuration")
        site, lib = found
        return Library(r["id"], r["site_url"], r["site_name"] or "", r["name"], r["drive_id"], site, lib,
                       tuple(self.cfg.archive_parts(site, lib)))  # fmt: skip

    def configured_libraries(self) -> list[Library]:
        """Libraries known to the local DB that are still configured (no network access)."""
        out = []
        for r in self.db.query("SELECT * FROM libraries ORDER BY id"):
            if self.cfg.find_library(r["site_url"], r["name"]):
                out.append(self._lib_from_db(r))
        return out

    # ------------------------------------------------------------ confirmation
    def plan_scope(self, plan_id: str) -> dict[str, Any]:
        row = self.db.one("SELECT scope FROM plans WHERE id=?", (plan_id,))
        return json.loads(row["scope"] or "{}") if row else {}

    def confirm_deletions(self, plan_id: str, who: str) -> None:
        plan = self.db.one("SELECT scope FROM plans WHERE id=?", (plan_id,))
        if not plan:
            raise ValueError("plan inconnu ; lancez d'abord « sharecellar plan »")
        scope = {**approval.confirmed_scope(self.db), **json.loads(plan["scope"] or "{}")}
        self.db.set_meta(approval.META_KEY, json.dumps(scope))
        self.db.execute("UPDATE plans SET confirmed_at=?, confirmed_by=? WHERE id=?",
                        (iso(utcnow()), who, plan_id))  # fmt: skip
        self.db.set_meta("deletions_confirmed", "1")
        self.db.set_meta("deletions_confirmed_plan", plan_id)
        self.db.set_meta("deletions_confirmed_by", who)
        self.audit.event(
            "deletions_confirmed", f"plan {plan_id}", actor=who, mode=self.cfg.effective_mode
        )

    def revoke_deletions(self, who: str = "system") -> None:
        self.db.set_meta("deletions_confirmed", "0")
        self.db.set_meta(approval.META_KEY, "{}")
        self.audit.event("deletions_revoked", actor=who, mode=self.cfg.effective_mode)

    @property
    def deletions_confirmed(self) -> bool:
        """True when every enabled library is covered by an authorisation."""
        return bool(approval.scope_of(self.cfg)) and not approval.unconfirmed(self.cfg, self.db)

    # -------------------------------------------------------------------- jobs
    def queue_job(self, kind: str, *, item_id: str | None = None, drive_id: str | None = None,
                  catalog_id: int | None = None, who: str = "") -> int:  # fmt: skip
        return self.db.insert(
            "INSERT INTO jobs(kind, drive_id, item_id, catalog_id, requested_by, created_at) "
            "VALUES (?,?,?,?,?,?)",
            (kind, drive_id, item_id, catalog_id, who, iso(utcnow())),
        )

    def process_jobs(self) -> int:
        """Run queued UI actions. Returns how many were handled."""
        jobs = self.db.query("SELECT * FROM jobs WHERE state='queued' ORDER BY id LIMIT 20")
        if not jobs:
            return 0
        done = 0
        archive_ids = [j for j in jobs if j["kind"] == "archive"]
        if archive_ids:
            ok = self._finish(archive_ids, lambda: self.run_now("job", [j["item_id"] for j in archive_ids]))  # fmt: skip
            done += len(archive_ids) if ok else 0
        for j in (j for j in jobs if j["kind"] == "restore"):

            def do(job=j):
                # A file edited on the NAS is pushed back as edited: the person who queued the job
                # saw it flagged in the UI (plain restore refuses it, see the web API).
                row = self.db.one("SELECT nas_state FROM catalog WHERE id=?", (job["catalog_id"],))
                with self.run_lock:
                    return restore(
                        self.cfg, self.db, self.graph, self.audit, int(job["catalog_id"]),
                        use_nas_version=bool(row and row["nas_state"] == "modified"),
                    )  # fmt: skip

            if self._finish([j], do):
                done += 1
        return done

    def _finish(self, jobs: list[Any], fn: Callable[[], Any]) -> bool:
        ids = [j["id"] for j in jobs]
        q = ",".join("?" * len(ids))
        self.db.execute(f"UPDATE jobs SET state='running' WHERE id IN ({q})", ids)  # noqa: S608
        try:
            res = fn()
            if res is None:  # run lock busy: try again later
                self.db.execute(f"UPDATE jobs SET state='queued' WHERE id IN ({q})", ids)  # noqa: S608
                return False
            state, result = "done", ("simulation : rien n'a été copié ni supprimé"
                                     if self.cfg.effective_mode == "dry-run" else str(res)[:300])  # fmt: skip
        except RestoreError as exc:
            state, result = "failed", str(exc)
        except Exception as exc:  # noqa: BLE001
            log.exception("job failed")
            state, result = "failed", f"{type(exc).__name__}: {exc}"[:300]
        self.db.execute(
            f"UPDATE jobs SET state=?, result=?, finished_at=? WHERE id IN ({q})",  # noqa: S608
            [state, result, iso(utcnow()), *ids],
        )
        return True

    # --------------------------------------------------------------- scheduler
    def next_run(self) -> datetime | None:
        try:
            return croniter(self.cfg.defaults.schedule, local_now()).get_next(datetime)
        except (ValueError, KeyError):
            return None

    def start_background(self) -> None:
        if not croniter.is_valid(self.cfg.defaults.schedule):
            raise ValueError(f"expression cron invalide : {self.cfg.defaults.schedule!r}")
        interrupted: list[int] = []
        if self.run_lock.acquire(blocking=False):  # busy: a command line run is going on
            try:
                interrupted = self._close_interrupted()
            finally:
                self.run_lock.release()
        loops = (
            (self._scheduler_loop, "scheduler"),
            (self._jobs_loop, "jobs"),
            (self._nas_edits_loop, "nas-edits"),
            (lambda: self._alerts_loop(interrupted), "alerts"),
        )
        for target, name in loops:
            t = threading.Thread(target=target, name=f"sharecellar-{name}", daemon=True)
            t.start()
            self._threads.append(t)

    def stop_background(self) -> None:
        self._stop.set()

    def _scheduler_loop(self) -> None:
        expr = self.cfg.defaults.schedule
        nxt = croniter(expr, local_now()).get_next(datetime)
        while not self._stop.wait(5):
            if self.cfg.defaults.schedule != expr:  # changed from the web UI
                expr = self.cfg.defaults.schedule
                nxt = croniter(expr, local_now()).get_next(datetime)
            if local_now() >= nxt:
                try:
                    if self.cfg.configured:  # nothing to archive before the set-up is done
                        self.run_now("schedule")
                except Exception:  # noqa: BLE001 - run_now has recorded it
                    log.exception("scheduled run crashed")
                nxt = croniter(expr, local_now()).get_next(datetime)

    def check_nas_edits(self) -> dict[str, int]:
        """Look for archived files edited on the NAS; in ``auto`` mode push the settled ones back."""
        counts = nasedits.scan(self.cfg, self.db, self.audit)
        auto = self.cfg.nas_edits.mode == "auto" and counts["modified"]
        if auto and self.run_lock.acquire(blocking=False):  # never in the middle of an archive run
            try:
                counts.update(nasedits.promote_due(self.cfg, self.db, self.graph, self.audit))
            finally:
                self.run_lock.release()
        return counts

    def _nas_edits_loop(self) -> None:
        waited = 0
        while not self._stop.wait(5):
            waited += 5  # read the interval each time: it can be changed from the web UI
            if waited < (
                30 if self.last_nas_scan is None else self.cfg.nas_edits.scan_minutes * 60
            ):
                continue
            waited = 0
            try:
                self.last_nas_scan = self.check_nas_edits()
            except Exception:  # noqa: BLE001
                log.exception("NAS edits scan failed")
                self.last_nas_scan = {}

    def _alerts_loop(self, interrupted: list[int]) -> None:
        self.alerts.interrupted(interrupted)
        while not self._stop.wait(30):
            try:
                self.alerts.tick(self.next_run())
            except Exception:  # noqa: BLE001
                log.exception("periodic alerts failed")

    def _jobs_loop(self) -> None:
        while not self._stop.wait(3):
            try:
                self.process_jobs()
            except Exception:  # noqa: BLE001
                log.exception("job worker error")
            time.sleep(0)
