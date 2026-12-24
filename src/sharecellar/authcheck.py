"""The connection test shared by ``sharecellar auth-check`` and the web assistant. Read-only."""

from __future__ import annotations

import base64
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .config import AppConfig
from .graph.api import GraphAPI, GraphError
from .util import human_size

BROAD_ROLES = {"Sites.Read.All", "Sites.ReadWrite.All", "Sites.FullControl.All"}

# The errors seen while setting up, said in plain French.
HINTS = {
    "AADSTS700027": "le certificat n'est pas reconnu : chargez le certificat public dans Entra "
    "(Certificats et secrets), puis attendez quelques minutes.",
    "AADSTS700016": "cet ID d'application (client) n'existe pas dans ce tenant : vérifiez les deux identifiants.",
    "AADSTS90002": "tenant introuvable : vérifiez l'ID de l'annuaire (locataire).",
    "AADSTS7000215": "secret client refusé : il est faux ou expiré.",
}


def hint(exc: Exception) -> str:
    """What to do about an authentication error; empty when nothing useful can be said."""
    text = str(exc)
    for code, advice in HINTS.items():
        if code in text:
            return advice
    if "authority configuration" in text or "invalid_tenant" in text:
        return "tenant introuvable ou Microsoft injoignable : vérifiez l'ID de l'annuaire et l'accès à Internet."
    if isinstance(exc, OSError):
        return "impossible de joindre Microsoft : vérifiez l'accès à Internet et l'heure du NAS."
    return ""


def token_claims(token: str) -> dict[str, Any]:
    """The readable part of an access token (tenant, application, roles). Never the token itself."""
    try:
        part = token.split(".")[1]
        return dict(json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))))
    except (IndexError, ValueError, TypeError):
        return {}


def role_checks(claims: dict[str, Any]) -> list[tuple[str, str]]:
    roles = set(claims.get("roles", []))
    out = [("info", f"rôles de l'application : {', '.join(claims.get('roles', [])) or 'aucun'}")]
    if "Sites.Selected" not in roles and not {"Sites.Read.All", "Sites.ReadWrite.All"} & roles:
        out.append(("fail", "ni Sites.Selected ni Sites.*.All n'est accordé (consentement administrateur manquant ?)"))  # fmt: skip
    if BROAD_ROLES & roles:
        out.append(("warn", "permission large Sites.*.All détectée : préférez Sites.Selected (moindre privilège)"))  # fmt: skip
    return out


def auth_check(
    cfg: AppConfig, token: Callable[[], str], graph: Callable[[], GraphAPI]
) -> tuple[list[tuple[str, str]], int]:
    """(level, message) lines, level among ok / info / warn / fail, and the command's exit code."""
    lines: list[tuple[str, str]] = []
    # 1. token
    try:
        claims = token_claims(token())
    except Exception as exc:  # noqa: BLE001
        lines.append(("fail", f"échec de l'authentification : {type(exc).__name__}: {exc}"))
        if advice := hint(exc):
            lines.append(("info", advice))
        return lines, 2
    lines.append(("ok", f"jeton obtenu pour le tenant {claims.get('tid')} (application {claims.get('appid') or claims.get('azp')})"))  # fmt: skip
    lines += role_checks(claims)
    # 2. sites & libraries
    if cfg.sites:
        client = graph()
    for site in cfg.sites:
        try:
            info = client.resolve_site(site.url)
            drives = {d["name"].lower(): d for d in client.list_drives(info["id"])}
            lines.append(("ok", f"site {site.url} -> '{info['name']}'"))
            for lib in site.libraries:
                d = drives.get(lib.name.lower())
                if not d:
                    lines.append(("fail", f"bibliothèque '{lib.name}' introuvable (disponibles : {', '.join(x['name'] for x in drives.values())})"))  # fmt: skip
                    continue
                if not client.get_item(d["id"], "root"):
                    lines.append(("fail", f"lecture impossible de '{lib.name}'"))
                    continue
                q = client.drive_quota(d["id"])
                lines.append(("ok", f"bibliothèque '{lib.name}' : lisible ; quota utilisé {human_size(q.get('used', 0))} sur {human_size(q.get('total', 0))}"))  # fmt: skip
        except GraphError as exc:
            lines.append(("fail", f"site {site.url}: {exc}"))
    # 3. destination
    root = Path(cfg.destination.root)
    try:
        root.mkdir(parents=True, exist_ok=True)
        probe = root / ".sharecellar-probe"
        probe.write_text("x")
        probe.unlink()
        lines.append(("ok", f"dossier d'archive accessible en écriture : {root} ({human_size(shutil.disk_usage(root).free)} libres)"))  # fmt: skip
    except OSError as exc:
        lines.append(("fail", f"dossier d'archive inaccessible en écriture : {exc}"))
    if not cfg.destination.unc_prefix:
        lines.append(("warn", "destination.unc_prefix est vide : les raccourcis ne peuvent pas encore pointer vers le NAS"))  # fmt: skip
    return lines, 1 if any(level == "fail" for level, _ in lines) else 0
