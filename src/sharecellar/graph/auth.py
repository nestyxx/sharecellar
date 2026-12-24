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
        if not cfg.configured:
            raise ConfigError(
                "ShareCellar n'est pas encore connecté à Microsoft 365 : ouvrez « Paramètres → "
                "Connexion » dans l'interface web, ou renseignez config.yaml"
            )
        self._cfg = cfg
        self._lock = threading.Lock()
        self._app: msal.ConfidentialClientApplication | None = None
        self._credential = self._build_credential()  # fails fast on missing/invalid files

    def _build_credential(self) -> str | dict:
        cfg = self._cfg
        assert cfg.auth is not None  # checked by __init__
        if cfg.auth.type == "certificate":
            cert_path, key_path = Path(cfg.auth.cert_path or ""), Path(cfg.auth.key_path or "")
            for p in (cert_path, key_path):
                if not p.is_file():
                    raise ConfigError(f"auth : fichier introuvable : {p}")
            try:
                thumb = _thumbprint(cert_path.read_bytes())
            except ValueError as exc:
                raise ConfigError(f"auth : {cert_path} n'est pas un certificat PEM valide") from exc
            return {
                "private_key": key_path.read_text(encoding="utf-8"),
                "thumbprint": thumb,
                "public_certificate": cert_path.read_text(encoding="utf-8"),
            }
        return cfg.read_client_secret()

    def _client(self) -> msal.ConfidentialClientApplication:
        if self._app is None:  # lazy: msal performs authority discovery over the network
            cfg = self._cfg
            self._app = msal.ConfidentialClientApplication(
                cfg.client_id,
                authority=f"{cfg.authority_host.rstrip('/')}/{cfg.tenant_id}",
                client_credential=self._credential,
            )
        return self._app

    def token(self) -> str:
        with self._lock:
            result = self._client().acquire_token_for_client(scopes=SCOPE)
        if "access_token" not in result:
            # error_description can echo identifiers but never secrets; keep it short.
            code = result.get("error", "unknown_error")
            desc = str(result.get("error_description", ""))[:300]
            raise GraphUnauthorized(401, code, desc)
        return str(result["access_token"])
