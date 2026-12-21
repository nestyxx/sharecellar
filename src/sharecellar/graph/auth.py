"""Entra ID client-credentials authentication (certificate preferred, secret accepted)."""

from __future__ import annotations

import threading
from pathlib import Path

import msal
from cryptography import x509
from cryptography.hazmat.primitives import hashes

from ..config import AppConfig, ConfigError
from .api import GraphUnauthorized

SCOPE = ["https://graph.microsoft.com/.default"]


def _thumbprint(cert_pem: bytes) -> str:
    cert = x509.load_pem_x509_certificate(cert_pem)
    return cert.fingerprint(hashes.SHA1()).hex().upper()  # noqa: S303 - required by Entra


class TokenProvider:
    """Thread-safe access-token provider. Never logs or exposes secrets."""

    def __init__(self, cfg: AppConfig):
        self._cfg = cfg
        self._lock = threading.Lock()
        authority = f"{cfg.authority_host.rstrip('/')}/{cfg.tenant_id}"
        if cfg.auth.type == "certificate":
            cert_path, key_path = Path(cfg.auth.cert_path or ""), Path(cfg.auth.key_path or "")
            for p in (cert_path, key_path):
                if not p.is_file():
                    raise ConfigError(f"auth: file not found: {p}")
            credential: str | dict = {
                "private_key": key_path.read_text(encoding="utf-8"),
                "thumbprint": _thumbprint(cert_path.read_bytes()),
                "public_certificate": cert_path.read_text(encoding="utf-8"),
            }
        else:
            credential = cfg.read_client_secret()
        self._app = msal.ConfidentialClientApplication(
            cfg.client_id, authority=authority, client_credential=credential
        )

    def token(self) -> str:
        with self._lock:
            result = self._app.acquire_token_for_client(scopes=SCOPE)
        if "access_token" not in result:
            # error_description can echo identifiers but never secrets; keep it short.
            code = result.get("error", "unknown_error")
            desc = str(result.get("error_description", ""))[:300]
            raise GraphUnauthorized(401, code, desc)
        return str(result["access_token"])
