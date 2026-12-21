"""Permanent, append-only audit journal, written as plain files in ``<archive>/logs/``.

    logs/journal.log      everything that happens, one readable line each, grouped by day
    logs/journal.jsonl    the same, machine-readable, hash-chained (``sharecellar audit-verify``)
    logs/runs.log         one line per run: what changed since the last one
    logs/runs/<date>_<time>_run-<n>.log   the detail of each run

The tool never rotates, truncates or deletes these files. Every JSONL line carries a ``chain``
value — SHA-256 over the previous chain value and the line body — so any later edit or removal
of a line is detectable. The ``.log`` files are views for humans, rebuilt from the JSONL.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from .util import human_size, iso, parse_iso, utcnow

ACTIONS = {
    "detected", "copied", "verified", "deleted", "stub_created", "restored", "error",
    "nas_modified", "nas_missing",
}  # fmt: skip
# "skipped:<reason>" and "event:<name>" (runs, rules, logins, emergency stop...) are also valid.

GENESIS = "0" * 64


LABELS: dict[str, dict[str, str]] = {
    "fr": {
        "detected": "Détecté",
        "copied": "Copié",
        "verified": "Vérifié",
        "deleted": "Supprimé de SharePoint",
        "stub_created": "Raccourci créé",
        "restored": "Remis dans SharePoint",
        "error": "ERREUR",
        "nas_modified": "Modifié sur le NAS",
        "nas_missing": "Introuvable sur le NAS",
        "skipped": "Ignoré",
        "event": "Événement",
        "run": "Passage",
        "run_started": "démarre",
        "run_finished": "terminé",
        "ev_service_started": "Service démarré",
        "ev_login": "Connexion",
        "ev_login_failed": "Connexion refusée",
        "ev_user_created": "Compte créé",
        "ev_password_changed": "Mot de passe changé",
        "ev_deletions_confirmed": "Suppressions autorisées",
        "ev_deletions_revoked": "Autorisation retirée",
        "ev_emergency_stop": "ARRÊT D'URGENCE",
        "ev_emergency_stop_lifted": "Arrêt d'urgence levé",
        "ev_restore_requested": "Restauration demandée",
        "ev_rule_set": "Règle enregistrée",
        "ev_rule_removed": "Règle supprimée",
        "ev_config_changed": "Configuration modifiée",
        "candidates": "candidats",
        "archived": "archivés",
        "skipped_n": "ignorés",
        "errors": "erreurs",
        "day": "Jour",
        "since": "depuis",
        "status": "statut",
        "mode": "mode",
        "files": "fichiers",
        "header_runs": "Un passage par ligne. Le détail de chacun est dans le dossier « runs ».",
        "header_journal": "Journal permanent de ShareCellar, jamais purgé. Version lisible de journal.jsonl.",
        "header_run": "Détail du passage",
    },
    "en": {
        "detected": "Detected",
        "copied": "Copied",
        "verified": "Verified",
        "deleted": "Deleted from SharePoint",
        "stub_created": "Shortcut created",
        "restored": "Restored to SharePoint",
        "error": "ERROR",
        "nas_modified": "Modified on the NAS",
        "nas_missing": "Missing on the NAS",
        "skipped": "Skipped",
        "event": "Event",
        "run": "Run",
        "run_started": "starts",
        "run_finished": "finished",
        "ev_service_started": "Service started",
        "ev_login": "Sign-in",
        "ev_login_failed": "Sign-in refused",
        "ev_user_created": "Account created",
        "ev_password_changed": "Password changed",
        "ev_deletions_confirmed": "Deletions authorized",
        "ev_deletions_revoked": "Authorization withdrawn",
        "ev_emergency_stop": "EMERGENCY STOP",
        "ev_emergency_stop_lifted": "Emergency stop lifted",
        "ev_restore_requested": "Restore requested",
        "ev_rule_set": "Rule saved",
        "ev_rule_removed": "Rule removed",
        "ev_config_changed": "Configuration changed",
        "candidates": "candidates",
        "archived": "archived",
        "skipped_n": "skipped",
        "errors": "errors",
        "day": "Day",
        "since": "since",
        "status": "status",
        "mode": "mode",
        "files": "files",
        "header_runs": "One run per line. Each run's detail is in the 'runs' folder.",
        "header_journal": "ShareCellar's permanent journal, never purged. Readable version of journal.jsonl.",
        "header_run": "Run detail",
    },
}
SKIP_REASONS: dict[str, dict[str, str]] = {
    "fr": {"pinned": "épinglé", "checked_out": "extrait (en cours de modification)", "modified_during_archive": "modifié pendant l'archivage",
           "modified_since_detection": "modifié depuis la détection", "retention_label": "étiquette de rétention", "gone": "disparu de SharePoint",
           "no_longer_eligible": "plus assez ancien", "no_remote_hash": "pas d'empreinte côté SharePoint"},
    "en": {"pinned": "pinned", "checked_out": "checked out", "modified_during_archive": "modified during archiving",
           "modified_since_detection": "modified since detection", "retention_label": "retention label", "gone": "gone from SharePoint",
           "no_longer_eligible": "no longer old enough", "no_remote_hash": "no hash on the SharePoint side"},
}  # fmt: skip
TRIGGERS = {
    "fr": {
        "schedule": "planifié",
        "manual": "lancé à la main",
        "web": "depuis l'interface par",
        "cli": "en ligne de commande",
        "job": "action demandée",
    },
    "en": {
        "schedule": "scheduled",
        "manual": "started by hand",
        "web": "from the web UI by",
        "cli": "from the command line",
        "job": "requested action",
    },
}
LEGACY = (("audit.jsonl", "journal.jsonl"), ("audit.log", "journal.log"))


def _kv(detail: str | None) -> dict[str, str]:
    return dict(re.findall(r"(\w+)=(\S+)", detail or ""))


def _local(ts: str) -> datetime:
    d = parse_iso(ts) or utcnow()
    return d.astimezone()  # the container's TZ


class AuditLog:
    def __init__(self, directory: str | Path, language: str = "fr", multi_site: bool = False):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.lang = language if language in LABELS else "fr"
        self.multi_site = multi_site
        self.jsonl = self.dir / "journal.jsonl"
        self.text = self.dir / "journal.log"
        self.runs_log = self.dir / "runs.log"
        self.runs_dir = self.dir / "runs"
        self._lock = threading.Lock()
        self._run_files: dict[int, Path] = {}
        self._migrate_legacy()
        self._last = self._read_last_chain()
        self._last_day = self._read_last_day()

    # ---------------------------------------------------------------- legacy layout
    def _migrate_legacy(self) -> None:
        """Earlier versions wrote audit.jsonl/audit.log in <archive>/_ShareCellar/journal/."""
        olds = [self.dir, self.dir.parent / "_ShareCellar" / "journal"]
        for old in olds:
            if self.jsonl.exists() or not (old / "audit.jsonl").exists():
                continue
            for src_name, dst_name in LEGACY:
                src = old / src_name
                if src.exists():
                    os.replace(src, self.dir / dst_name)
            if old != self.dir:
                for d in (old, old.parent):
                    try:
                        d.rmdir()  # only if now empty
                    except OSError:
                        break
            self.rebuild_text()
            return

    def rebuild_text(self) -> None:
        """Regenerate journal.log (the readable view) from journal.jsonl."""
        tmp = self.text.with_name(self.text.name + ".tmp")
        with open(tmp, "w", encoding="utf-8", newline="\n") as out:
            out.write(f"# {LABELS[self.lang]['header_journal']}\n")
            day = ""
            if self.jsonl.exists():
                with open(self.jsonl, encoding="utf-8") as fh:
                    for line in fh:
                        try:
                            rec = json.loads(line)
                        except ValueError:
                            continue
                        d = _local(rec["ts"]).strftime("%Y-%m-%d")
                        if d != day:
                            day = d
                            out.write(f"\n--- {day} ---\n")
                        out.write(self._human(rec) + "\n")
        os.replace(tmp, self.text)

    def _read_last_day(self) -> str:
        if not self.jsonl.exists() or self.jsonl.stat().st_size == 0:
            return ""
        try:
            with open(self.jsonl, "rb") as fh:
                fh.seek(max(0, self.jsonl.stat().st_size - 4096))
                last = fh.read().splitlines()[-1]
            return _local(json.loads(last)["ts"]).strftime("%Y-%m-%d")
        except (ValueError, KeyError, IndexError):
            return ""

    def _read_last_chain(self) -> str:
        if not self.jsonl.exists() or self.jsonl.stat().st_size == 0:
            return GENESIS
        with open(self.jsonl, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 8192))
            tail = fh.read().splitlines()
        for line in reversed(tail):
            try:
                return str(json.loads(line)["chain"])
            except (ValueError, KeyError):
                continue
        return GENESIS

    def write(
        self,
        action: str,
        *,
        run_id: int | None = None,
        site: str | None = None,
        library: str | None = None,
        path: str | None = None,
        item_id: str | None = None,
        size: int | None = None,
        quickxor: str | None = None,
        modified: str | None = None,
        rule: str | None = None,
        duration_ms: int | None = None,
        detail: str | None = None,
        mode: str | None = None,
    ) -> dict[str, Any]:
        if not (action in ACTIONS or action.startswith(("skipped:", "event:"))):
            raise ValueError(f"unknown audit action {action!r}")
        rec: dict[str, Any] = {
            "ts": iso(utcnow()),
            "run": run_id,
            "mode": mode,
            "site": site,
            "library": library,
            "path": path,
            "item_id": item_id,
            "size": size,
            "quickxor": quickxor,
            "modified": modified,
            "rule": rule,
            "action": action,
            "duration_ms": duration_ms,
            "detail": detail,
        }
        with self._lock:
            body = json.dumps(rec, ensure_ascii=False, separators=(",", ":"))
            chain = hashlib.sha256((self._last + body).encode("utf-8")).hexdigest()
            line = body[:-1] + f',"chain":"{chain}"}}'
            with open(self.jsonl, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(line + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            self._write_text(rec)
            self._last = chain
        rec["chain"] = chain
        return rec

    def event(self, name: str, detail: str | None = None, *, run_id: int | None = None,
              mode: str | None = None, actor: str | None = None) -> dict[str, Any]:  # fmt: skip
        """Record something that is not a file action: a run, a rule change, a login, a stop..."""
        who = f"[{actor}] " if actor else ""
        return self.write(
            f"event:{name}", run_id=run_id, mode=mode, detail=(who + (detail or "")).strip() or None
        )

    def _write_text(self, rec: dict[str, Any]) -> None:
        """Append the readable line(s). A failure here never loses the (authoritative) JSONL line."""
        try:
            lang = LABELS[self.lang]
            local = _local(rec["ts"])
            first = not self.text.exists() or self.text.stat().st_size == 0
            with open(self.text, "a", encoding="utf-8", newline="\n") as fh:
                if first:
                    fh.write(f"# {lang['header_journal']}\n")
                day = local.strftime("%Y-%m-%d")
                if day != self._last_day:
                    fh.write(f"\n--- {day} ---\n")
                    self._last_day = day
                line = self._human(rec)
                if rec["action"] in {"event:run_started", "event:run_finished"}:
                    fh.write("\n")
                fh.write(line + "\n")
            self._run_text(rec, line)
        except OSError:
            pass

    def _run_text(self, rec: dict[str, Any], line: str) -> None:
        run = rec.get("run")
        if run is None:
            return
        lang = LABELS[self.lang]
        self.runs_dir.mkdir(exist_ok=True)
        if rec["action"] == "event:run_started":
            local = _local(rec["ts"])
            path = self.runs_dir / f"{local:%Y-%m-%d_%H%M}_run-{int(run):03d}.log"
            self._run_files[int(run)] = path
            path.write_text(
                f"# {lang['header_run']} #{run} — {local:%Y-%m-%d %H:%M:%S}\n\n", encoding="utf-8"
            )
        path = self._run_files.get(int(run))
        if path is None:  # run started before a restart: find its file
            found = sorted(self.runs_dir.glob(f"*_run-{int(run):03d}.log"))
            path = found[-1] if found else None
            if path is None:
                return
            self._run_files[int(run)] = path
        with open(path, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(line + "\n")
        if rec["action"] == "event:run_finished":
            kv = _kv(rec.get("detail"))
            local = _local(rec["ts"])
            with open(self.runs_log, "a", encoding="utf-8", newline="\n") as fh:
                if self.runs_log.stat().st_size == 0:
                    fh.write(f"# {lang['header_runs']}\n")
                fh.write(
                    f"{local:%Y-%m-%d %H:%M}  {lang['run']} #{run:<4} {rec.get('mode') or '-':<8} "
                    f"{kv.get('status', '?'):<8} {kv.get('candidates', '0')} {lang['candidates']}, "
                    f"{kv.get('archived', '0')} {lang['archived']}, {kv.get('skipped', '0')} {lang['skipped_n']}, "
                    f"{kv.get('errors', '0')} {lang['errors']}\n"
                )
            self._run_files.pop(int(run), None)

    def _human(self, r: dict[str, Any]) -> str:
        lang = LABELS[self.lang]
        local = _local(r["ts"])
        stamp = local.strftime("%Y-%m-%d %H:%M:%S")
        run = f"#{r['run']}" if r.get("run") is not None else ""
        action: str = r["action"]
        detail = r.get("detail") or ""
        if action in {"event:run_started", "event:run_finished"}:
            kv = _kv(detail)
            if action.endswith("started"):
                how = TRIGGERS[self.lang].get(
                    kv.get("trigger", "").split(":")[0], kv.get("trigger", "")
                )
                who = kv.get("trigger", "").partition(":")[2]
                text = f"== {lang['run']} #{r['run']} {lang['run_started']} ({r.get('mode') or '-'}, {how}{' ' + who if who else ''}) =="
            else:
                text = (
                    f"== {lang['run']} #{r['run']} {lang['run_finished']} : {kv.get('status', '?')} — "
                    f"{kv.get('candidates', '0')} {lang['candidates']}, {kv.get('archived', '0')} {lang['archived']}, "
                    f"{kv.get('skipped', '0')} {lang['skipped_n']}, {kv.get('errors', '0')} {lang['errors']} =="
                )
            return f"{stamp}  {run:<6} {text}"
        if action.startswith("event:"):
            name = action[6:]
            label = lang.get(f"ev_{name}", name)
            return (
                f"{stamp}  {run:<6} {lang['event']:<24} {label}{' — ' + detail if detail else ''}"
            )
        if action.startswith("skipped:"):
            reason = action[8:]
            label = lang["skipped"]
            why = SKIP_REASONS[self.lang].get(reason, reason)
            detail = f"{why}" + (f" ({detail})" if detail and detail != why else "")
        else:
            label = lang.get(action, action)
        where = r.get("path") or ""
        if self.multi_site and r.get("site"):
            where = f"[{str(r['site']).rstrip('/').rsplit('/', 1)[-1]}] {where}"
        bits = [where]
        if r.get("size") is not None:
            bits.append(human_size(r["size"]))
        if detail:
            bits.append(detail)
        return f"{stamp}  {run:<6} {label:<24} " + " · ".join(b for b in bits if b)

    # ------------------------------------------------------------ reading
    def tail(self, limit: int = 200, *, action: str | None = None, query: str | None = None):
        if not self.jsonl.exists():
            return []
        rows: list[dict[str, Any]] = []
        with open(self.jsonl, encoding="utf-8") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if action and not str(r.get("action", "")).startswith(action):
                    continue
                if query and query.lower() not in line.lower():
                    continue
                rows.append(r)
        return rows[-limit:][::-1]

    def verify(self) -> tuple[bool, int, str]:
        """Recompute the chain. Returns (ok, lines_checked, message)."""
        prev = GENESIS
        n = 0
        if not self.jsonl.exists():
            return True, 0, "no journal yet"
        with open(self.jsonl, encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
                line = line.rstrip("\n")
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    chain = obj.pop("chain")
                except (ValueError, KeyError):
                    return False, n, f"line {lineno}: malformed"
                body = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
                if hashlib.sha256((prev + body).encode("utf-8")).hexdigest() != chain:
                    return False, n, f"line {lineno}: chain mismatch (journal altered?)"
                prev = chain
                n += 1
        return True, n, "journal intact"
