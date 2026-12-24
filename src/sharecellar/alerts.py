"""What is worth telling someone, and when: failures, the certificate, the daily report.

Messages carry counts and errors, never file names. Nothing here may break a run: a message that
cannot be sent is recorded and shown in the web UI.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
from datetime import datetime, timedelta
from typing import Any

from . import incidents, notify
from .auditlog import MODES
from .config import AppConfig
from .db import Database
from .util import human_size, iso, local_now, parse_iso, utcnow

log = logging.getLogger("sharecellar.alerts")

ERRORS_KEY = "notify_errors"  # meta: {channel: {at, message}} while a channel is failing
REPORT_KEY = "report_sent_day"
CERT_KEY = "cert_alerted"
CERT_STEPS = (1, 7, 14, 30, 60)  # one warning at each, in days left
RETRY_AFTER = timedelta(hours=1)


def _when(value: str | datetime) -> str:
    dt = parse_iso(value) if isinstance(value, str) else value
    return dt.astimezone().strftime("%d/%m/%Y à %H:%M") if dt else "?"


def send_errors(db: Database) -> dict[str, dict[str, str]]:
    return json.loads(db.get_meta(ERRORS_KEY) or "{}")


def forget_errors(db: Database, channels: list[str]) -> None:
    errors = {c: e for c, e in send_errors(db).items() if c not in channels}
    db.set_meta(ERRORS_KEY, json.dumps(errors))


def deliver(db: Database, settings: notify.Settings, msg: notify.Message,
            channels: list[str] | None = None) -> dict[str, str]:  # fmt: skip
    """Send on the enabled channels. Returns ``{channel: reason}`` for those that failed."""
    failed: dict[str, str] = {}
    errors = send_errors(db)
    for channel in channels if channels is not None else settings.enabled_channels():
        try:
            notify.send(settings, channel, msg)
            errors.pop(channel, None)
        except notify.NotifyError as exc:
            log.warning("alerte non envoyée (%s) : %s", channel, exc)
            failed[channel] = str(exc)
            errors[channel] = {"at": iso(utcnow()), "message": str(exc)}
    db.set_meta(ERRORS_KEY, json.dumps(errors))
    return failed


class Alerts:
    def __init__(self, cfg: AppConfig, db: Database) -> None:
        self.cfg = cfg
        self.db = db
        self._tried: dict[str, datetime] = {}  # last failed attempt of a periodic message

    def settings(self) -> notify.Settings:
        return notify.load(self.cfg.data_dir)

    def _subject(self, settings: notify.Settings, text: str) -> str:
        return f"ShareCellar{' — ' + settings.name if settings.name else ''} : {text}"

    def _alert(self, text: str, lines: list[str]) -> None:
        """An immediate warning. Never raises: it is called from the middle of a failure."""
        try:
            settings = self.settings()
            if not settings.enabled_channels():
                return
            body = "\n".join([*lines, "", "Le détail est dans l'interface de ShareCellar."])
            deliver(
                self.db, settings, notify.Message(self._subject(settings, text), body, urgent=True)
            )
        except Exception:  # noqa: BLE001
            log.exception("could not send the alert")

    # --------------------------------------------------------------------- events
    def run_finished(self, run_id: int, *, expected_stop: bool = False) -> None:
        row = self.db.one("SELECT * FROM runs WHERE id=?", (run_id,))
        if not row or (row["status"] == "ok" and not row["errors"]):
            return
        if row["status"] == "stopped" and expected_stop:
            return  # emergency stop pressed, or the deletion cap: nothing is wrong
        what = {
            "failed": f"passage {run_id} en échec",
            "stopped": f"passage {run_id} arrêté avant la fin",
        }.get(row["status"], f"passage {run_id} terminé avec des erreurs")
        self._alert(what, [
            f"Le {what}, le {_when(row['finished_at'] or row['started_at'])} (mode {MODES.get(row['mode'], row['mode'])}).",
            f"{row['archived']} fichier(s) archivé(s), {row['errors']} erreur(s).",
            *([row["note"]] if row["note"] else []),
        ])  # fmt: skip

    def could_not_run(self, kind: str, message: str) -> None:
        what = "le passage n'a pas pu démarrer" if kind == "run" else "l'inventaire a échoué"
        self._alert(what, [f"Le {_when(utcnow())}, {what}.", message[:500]])

    def interrupted(self, run_ids: list[int]) -> None:
        for run_id in run_ids:
            self._alert(f"passage {run_id} interrompu", [
                f"Le passage {run_id} n'est pas allé au bout : ShareCellar s'est arrêté ou a redémarré pendant ce temps.",
                "Il reprendra là où il en était au prochain passage.",
            ])  # fmt: skip

    # ------------------------------------------------------------------- periodic
    def tick(self, next_run: datetime | None = None, now: datetime | None = None) -> None:
        """Called now and then by the service: the certificate warning and the daily report."""
        now = now or local_now()
        settings = self.settings()
        if not settings.enabled_channels():
            return
        self._certificate(settings, now)
        self._daily(settings, now, next_run)

    def _due(self, key: str, now: datetime) -> bool:
        return key not in self._tried or now - self._tried[key] >= RETRY_AFTER

    def _periodic(self, key: str, settings: notify.Settings, msg: notify.Message,
                  now: datetime) -> bool:  # fmt: skip
        """True once at least one channel took it; otherwise tried again in an hour."""
        failed = deliver(self.db, settings, msg)
        if len(failed) < len(settings.enabled_channels()):
            self._tried.pop(key, None)
            return True
        self._tried[key] = now
        return False

    def _certificate(self, settings: notify.Settings, now: datetime) -> None:
        cert = incidents.certificate_status(self.cfg, now)
        if not cert or not cert["warn"]:
            return
        if not cert["readable"]:
            mark = f"unreadable:{cert['path']}"
            what = "certificat illisible"
            lines = [f"Le certificat de connexion à Microsoft 365 est illisible : {cert['path']}"]
        else:
            step = 0 if cert["expired"] else next(s for s in CERT_STEPS if cert["days_left"] < s)
            mark = f"{cert['expires']}:{step}"
            day = _when(cert["expires"])
            if cert["expired"]:
                what = "certificat expiré"
                lines = [f"Le certificat de connexion à Microsoft 365 a expiré le {day}.",
                         "Plus aucun passage ne peut s'exécuter tant qu'il n'est pas renouvelé."]  # fmt: skip
            else:
                what = f"certificat à renouveler ({cert['days_left']} jour(s))"
                lines = [f"Le certificat de connexion à Microsoft 365 expire le {day}.",
                         "Renouvelez-le avant cette date (guide « Application Entra »)."]  # fmt: skip
        if self.db.get_meta(CERT_KEY) == mark or not self._due("cert", now):
            return
        msg = notify.Message(self._subject(settings, what), "\n".join(lines), urgent=True)
        if self._periodic("cert", settings, msg, now):
            self.db.set_meta(CERT_KEY, mark)

    def _daily(self, settings: notify.Settings, now: datetime, next_run: datetime | None) -> None:
        today = now.date().isoformat()
        if not settings.daily_report or now.strftime("%H:%M") < settings.report_time:
            return
        if self.db.get_meta(REPORT_KEY) == today or not self._due("report", now):
            return
        if self._periodic("report", settings, self.report(settings, now, next_run), now):
            self.db.set_meta(REPORT_KEY, today)

    def skip_today_if_past(self, settings: notify.Settings, now: datetime | None = None) -> None:
        """A report switched on in the afternoon starts tomorrow, not at once."""
        now = now or local_now()
        if now.strftime("%H:%M") >= settings.report_time:
            self.db.set_meta(REPORT_KEY, now.date().isoformat())

    # --------------------------------------------------------------------- report
    def report(self, settings: notify.Settings, now: datetime | None = None,
               next_run: datetime | None = None) -> notify.Message:  # fmt: skip
        now = now or local_now()
        runs = self.db.query(
            "SELECT * FROM runs WHERE started_at>=?", (iso(now - timedelta(hours=24)),)
        )
        count = {
            s: sum(r["status"] == s for r in runs) for s in ("ok", "failed", "stopped", "running")
        }
        archived = sum(r["archived"] for r in runs)
        errors = sum(r["errors"] for r in runs)
        total: Any = self.db.one(
            "SELECT count(*) n, coalesce(sum(size),0) b FROM catalog WHERE state='archived'"
        )

        check: list[str] = []
        failure = incidents.last_failure(self.db, now)
        if failure and not failure["resolved"]:
            check.append(f"Dernier échec le {_when(failure['at'])} : {failure['message'][:300]}")
        cert = incidents.certificate_status(self.cfg, now)
        if cert and cert["warn"]:
            if not cert["readable"]:
                check.append("Le certificat de connexion à Microsoft 365 est illisible.")
            elif cert["expired"]:
                check.append("Le certificat de connexion à Microsoft 365 a expiré.")
            else:
                check.append(f"Le certificat expire dans {cert['days_left']} jour(s).")
        stuck = self.db.one("SELECT count(*) c FROM catalog WHERE state='failed'")["c"]
        if stuck:
            check.append(f"{stuck} fichier(s) en erreur, à relancer depuis le catalogue.")
        if os.path.exists(self.cfg.safety.kill_switch_file):
            check.append("L'arrêt d'urgence est actif : aucun passage ne s'exécute.")
        try:
            free = shutil.disk_usage(self.cfg.destination.root).free
        except OSError:
            free = None
            check.append("Le dossier d'archive est inaccessible.")

        lines = [f"Rapport de ShareCellar du {_when(now)}."]
        if check:
            lines += ["", "À vérifier :", *[f"- {c}" for c in check]]
        lines += ["", "Dernières 24 heures :"]
        if runs:
            states = [f"{count['ok']} réussi(s)", f"{count['failed']} en échec",
                      f"{count['stopped']} arrêté(s)"]  # fmt: skip
            if count["running"]:
                states.append(f"{count['running']} en cours")
            lines += [f"- {len(runs)} passage(s) : {', '.join(states)}",
                      f"- {archived} fichier(s) archivé(s) ({human_size(sum(r['bytes_archived'] for r in runs))}), {errors} erreur(s)"]  # fmt: skip
        else:
            lines.append("- aucun passage")
        lines += ["", "État :",
                  f"- Mode : {MODES[self.cfg.effective_mode]}",
                  f"- Archivés au total : {total['n']} fichier(s), {human_size(total['b'])}"]  # fmt: skip
        copied = self.db.one("SELECT count(*) c FROM catalog WHERE state='stored'")["c"]
        if copied:
            lines.append(f"- Copiés sur le NAS, encore dans SharePoint : {copied} fichier(s)")
        if free is not None:
            lines.append(f"- Espace libre sur le volume d'archive : {human_size(free)}")
        if next_run:
            lines.append(f"- Prochain passage : {_when(next_run)}")
        if cert and cert["readable"]:
            lines.append(f"- Certificat valable jusqu'au {parse_iso(cert['expires']):%d/%m/%Y}")

        verdict = "à vérifier" if check else "tout va bien"
        subject = self._subject(settings, f"rapport du {now:%d/%m/%Y}, {verdict}")
        return notify.Message(subject, "\n".join(lines), urgent=bool(check))
