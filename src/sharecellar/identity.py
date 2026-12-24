"""The Microsoft 365 connection set up from the web assistant, kept in ``<data_dir>/identity/``.

``config.yaml`` wins: this is only used when it names no tenant, no client and no certificate.
The private key is generated here; it is never sent out and none can be imported.

    identity.json            the active connection (tenant, client, certificate), written last
    pending.json             a certificate generated but not yet proven against Microsoft
    certs/<thumbprint>/      cert.pem (public) and key.pem (private)
"""

from __future__ import annotations

import json
import os
import re
import shutil
from datetime import timedelta
from pathlib import Path
from typing import Any

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from .util import iso, utcnow

KEYS = ("tenant_id", "client_id", "auth")  # what config.yaml holds when it decides the connection
CERT_YEARS = 2
_GUID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}")
_CERT_ID = re.compile(r"[0-9A-F]{40}")


def check_guid(value: str, what: str) -> str:
    """Only a plain identifier: never a name, a path or ``common`` (it ends up in the sign-in URL)."""
    v = value.strip().lower()
    if not _GUID.fullmatch(v) or not v.strip("0-"):
        raise ValueError(
            f"{what} : identifiant attendu au format 00000000-0000-0000-0000-000000000000"
        )
    return v


def directory(data_dir: str | os.PathLike[str]) -> Path:
    return Path(data_dir) / "identity"


def _read(path: Path) -> dict[str, Any] | None:
    from .config import ConfigError

    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not _CERT_ID.fullmatch(str(data["cert"])):
            raise ValueError("certificat inconnu")
    except (ValueError, KeyError, TypeError) as exc:
        raise ConfigError(
            f"{path} est illisible ({exc}). Supprimez le dossier {path.parent} "
            "(ou « sharecellar identity reset ») pour repartir de zéro."
        ) from exc
    return data


def _write(path: Path, data: dict[str, Any]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def cert_files(data_dir: str | os.PathLike[str], cert_id: str) -> tuple[Path, Path]:
    folder = directory(data_dir) / "certs" / cert_id
    return folder / "cert.pem", folder / "key.pem"


def auth_for(data_dir: str | os.PathLike[str], cert_id: str) -> dict[str, str]:
    cert, key = cert_files(data_dir, cert_id)
    return {"type": "certificate", "cert_path": str(cert), "key_path": str(key)}


def active(data_dir: str | os.PathLike[str]) -> dict[str, Any] | None:
    return _read(directory(data_dir) / "identity.json")


def pending_id(data_dir: str | os.PathLike[str]) -> str | None:
    p = _read(directory(data_dir) / "pending.json")
    return str(p["cert"]) if p else None


def with_stored_identity(raw: dict[str, Any]) -> dict[str, Any]:
    """``raw`` completed with the stored connection, unless it already says anything about one."""
    if any(raw.get(k) for k in KEYS):
        return raw
    data_dir = raw.get("data_dir") or "/data"
    found = active(data_dir)
    if not found:
        return raw
    return {
        **raw,
        "tenant_id": found.get("tenant_id"),
        "client_id": found.get("client_id"),
        "auth": auth_for(data_dir, found["cert"]),
    }


def certificate_info(path: str | os.PathLike[str]) -> dict[str, Any] | None:
    """What may be shown about a certificate; None when there is no readable one."""
    try:
        cert = x509.load_pem_x509_certificate(Path(path).read_bytes())
    except (OSError, ValueError):
        return None
    ends = cert.not_valid_after_utc
    return {
        # SHA-1 is what Entra displays next to an uploaded certificate
        "thumbprint": cert.fingerprint(hashes.SHA1()).hex().upper(),  # noqa: S303
        "expires": iso(ends),
        "days_left": (ends - utcnow()).days,
    }


def _private(path: Path, content: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(content)


def generate_certificate(data_dir: str | os.PathLike[str], years: int = CERT_YEARS) -> str:
    """A new key pair, waiting to be proven. The active one, if any, is left alone. Returns its id."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ShareCellar")])
    now = utcnow()
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365 * years))
        .sign(key, hashes.SHA256())
    )
    cert_id = cert.fingerprint(hashes.SHA1()).hex().upper()  # noqa: S303
    cert_path, key_path = cert_files(data_dir, cert_id)
    root = directory(data_dir)
    for folder in (root, root / "certs", cert_path.parent):
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    _private(
        key_path,
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    _write(root / "pending.json", {"cert": cert_id})
    _prune(data_dir)
    return cert_id


def discard_pending(data_dir: str | os.PathLike[str]) -> None:
    (directory(data_dir) / "pending.json").unlink(missing_ok=True)
    _prune(data_dir)


def activate(
    data_dir: str | os.PathLike[str], tenant_id: str, client_id: str, cert_id: str
) -> None:
    """Make this connection the one in use. Call only once Microsoft has accepted it."""
    root = directory(data_dir)
    _write(
        root / "identity.json",
        {"tenant_id": tenant_id, "client_id": client_id, "cert": cert_id, "since": iso(utcnow())},
    )
    (root / "pending.json").unlink(missing_ok=True)
    _prune(data_dir)


def reset(data_dir: str | os.PathLike[str]) -> bool:
    """Forget the connection set up from the web, keys included. True when there was one."""
    root = directory(data_dir)
    if not root.exists():
        return False
    shutil.rmtree(root)
    return True


def _prune(data_dir: str | os.PathLike[str]) -> None:
    """Delete every key pair that is neither in use nor waiting."""
    found = active(data_dir)
    keep = {found["cert"] if found else None, pending_id(data_dir)}
    certs = directory(data_dir) / "certs"
    for folder in certs.iterdir() if certs.is_dir() else []:
        if folder.name not in keep:
            shutil.rmtree(folder, ignore_errors=True)
