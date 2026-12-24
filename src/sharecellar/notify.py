"""Alert channels, e-mail (SMTP) and ntfy: their settings and how a message is sent.

The settings are chosen in the web UI and live in ``<data_dir>/notifications.json``, apart from
config.yaml and settings.yaml because they hold a password and a token. Neither is ever sent back to
the browser.
"""

from __future__ import annotations

import json
import os
import re
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

SETTINGS_FILE = "notifications.json"
CHANNELS = {"email": "E-mail", "ntfy": "ntfy"}
TIMEOUT_S = 20
NTFY_MAX_BYTES = 3500  # beyond 4096, ntfy turns the message into an attachment


class NotifyError(Exception):
    """A message in French that can be shown as is."""


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EmailSettings(_Base):
    enabled: bool = False
    host: str = Field("", max_length=200)
    port: int = Field(587, ge=1, le=65535)
    security: Literal["starttls", "ssl", "none"] = "starttls"
    username: str = Field("", max_length=200)
    password: str = Field("", max_length=500)
    sender: str = Field("", max_length=200)
    recipients: list[str] = Field(default_factory=list, max_length=10)


class NtfySettings(_Base):
    enabled: bool = False
    url: str = Field("https://ntfy.sh", max_length=300)
    topic: str = Field("", max_length=64)
    token: str = Field("", max_length=200)


class Settings(_Base):
    name: str = Field("", max_length=60)  # tells one installation from another in the messages
    daily_report: bool = False
    report_time: str = "07:00"
    email: EmailSettings = Field(default_factory=EmailSettings)
    ntfy: NtfySettings = Field(default_factory=NtfySettings)

    def enabled_channels(self) -> list[str]:
        return [c for c in CHANNELS if getattr(self, c).enabled]


@dataclass
class Message:
    subject: str
    body: str
    urgent: bool = False


def _path(data_dir: str | os.PathLike[str]) -> Path:
    return Path(data_dir) / SETTINGS_FILE


def load(data_dir: str | os.PathLike[str]) -> Settings:
    p = _path(data_dir)
    if not p.is_file():
        return Settings()
    try:
        return Settings.model_validate_json(p.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as exc:
        raise NotifyError(f"le fichier des alertes est illisible : {p}") from exc


def save(data_dir: str | os.PathLike[str], settings: Settings) -> None:
    p = _path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(settings.model_dump(), fh, ensure_ascii=False, indent=2)
    os.replace(tmp, p)


def public(settings: Settings) -> dict[str, Any]:
    """What the browser may see: whether a secret is stored, never the secret."""
    data = settings.model_dump()
    data["email"]["password_set"] = bool(data["email"].pop("password"))
    data["ntfy"]["token_set"] = bool(data["ntfy"].pop("token"))
    return data


def merge(current: Settings, incoming: dict[str, Any]) -> Settings:
    """The settings sent by the page. A secret left out (``None``) is kept, but only for the server
    it was typed for: otherwise changing the address would be enough to have it sent elsewhere."""
    email = dict(incoming.get("email") or {})
    ntfy = dict(incoming.get("ntfy") or {})
    if email.get("password") is None:
        moved = any(
            str(email.get(k, "")).strip() != str(getattr(current.email, k))
            for k in ("host", "port", "security", "username")
        )
        if not str(email.get("username", "")).strip():
            email["password"] = ""
        elif moved and current.email.password:
            raise NotifyError(
                "le serveur ou le compte a changé : saisissez de nouveau le mot de passe"
            )
        else:
            email["password"] = current.email.password
    if ntfy.get("token") is None:
        moved = str(ntfy.get("url", "")).strip().rstrip("/") != current.ntfy.url.rstrip("/")
        if moved and current.ntfy.token:
            raise NotifyError("l'adresse du serveur ntfy a changé : saisissez de nouveau le jeton")
        ntfy["token"] = current.ntfy.token
    try:
        new = Settings.model_validate({**incoming, "email": email, "ntfy": ntfy})
    except ValidationError as exc:
        where = ".".join(str(x) for x in exc.errors()[0]["loc"])
        raise NotifyError(f"valeur refusée : {where}") from exc
    check(new)
    return new


def check(s: Settings) -> None:
    """What a channel needs before it can be switched on."""
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", s.report_time):
        raise NotifyError("l'heure du rapport doit être au format HH:MM")
    if any(c in s.name for c in "\r\n"):
        raise NotifyError("le nom de l'installation doit tenir sur une ligne")
    if s.daily_report and not s.enabled_channels():
        raise NotifyError("activez l'e-mail ou ntfy pour recevoir le rapport quotidien")
    e = s.email
    if e.enabled:
        if not e.host:
            raise NotifyError("indiquez le serveur SMTP")
        addresses = [e.sender, *e.recipients]
        if not e.recipients or not all(
            re.fullmatch(r"[^@\s,;<>]+@[^@\s,;<>]+", a) for a in addresses
        ):
            raise NotifyError(
                "indiquez une adresse d'expéditeur et au moins un destinataire valides"
            )
        if e.security == "none" and e.username:
            raise NotifyError(
                "un mot de passe ne s'envoie pas sans chiffrement : choisissez STARTTLS ou SSL"
            )
        if e.username and not e.password:
            raise NotifyError("indiquez le mot de passe du compte SMTP")
    n = s.ntfy
    if n.enabled:
        u = urlparse(n.url)
        if u.scheme not in ("http", "https") or not u.netloc:
            raise NotifyError("l'adresse du serveur ntfy doit commencer par https:// (ou http://)")
        if not re.fullmatch(r"[-_A-Za-z0-9]{1,64}", n.topic):
            raise NotifyError("le sujet ntfy se compose de lettres, chiffres, tirets et soulignés")


def _send_email(e: EmailSettings, msg: Message) -> None:
    mail = EmailMessage()
    mail["Subject"] = msg.subject
    mail["From"] = e.sender
    mail["To"] = ", ".join(e.recipients)
    mail["Date"] = formatdate(localtime=True)
    mail["Message-ID"] = make_msgid(domain=e.sender.rsplit("@", 1)[-1])
    mail["Auto-Submitted"] = "auto-generated"
    mail.set_content(msg.body)
    context = ssl.create_default_context()
    if e.security == "ssl":
        server: smtplib.SMTP = smtplib.SMTP_SSL(e.host, e.port, timeout=TIMEOUT_S, context=context)
    else:
        server = smtplib.SMTP(e.host, e.port, timeout=TIMEOUT_S)
    with server:
        if e.security == "starttls":
            server.starttls(context=context)
        if e.username:
            server.login(e.username, e.password)
        server.send_message(mail)


def _send_ntfy(n: NtfySettings, msg: Message) -> None:
    text = msg.body.encode("utf-8")[:NTFY_MAX_BYTES].decode("utf-8", "ignore")
    headers = {"Authorization": f"Bearer {n.token}"} if n.token else {}
    payload = {
        "topic": n.topic,
        "title": msg.subject,
        "message": text,
        "priority": 4 if msg.urgent else 3,
        "tags": ["warning" if msg.urgent else "white_check_mark"],
    }
    res = httpx.post(n.url.rstrip("/") + "/", json=payload, headers=headers, timeout=TIMEOUT_S)
    if res.status_code != 200:
        raise NotifyError(f"le serveur ntfy a répondu {res.status_code}")


def send(settings: Settings, channel: str, msg: Message) -> None:
    """Send on one channel, or raise ``NotifyError`` with a reason that can be shown."""
    try:
        if channel == "email":
            _send_email(settings.email, msg)
        else:
            _send_ntfy(settings.ntfy, msg)
    except NotifyError:
        raise
    except smtplib.SMTPAuthenticationError as exc:
        raise NotifyError(
            f"le serveur SMTP refuse le compte ou le mot de passe ({exc.smtp_code})"
        ) from exc
    except (OSError, smtplib.SMTPException, httpx.HTTPError, ValueError) as exc:
        raise NotifyError(f"{type(exc).__name__}: {exc}"[:250]) from exc
