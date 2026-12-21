"""Local authentication: scrypt password hashes, signed session cookies, throttling, LAN gate."""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import threading
import time
from pathlib import Path

SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**15, 8, 1
MIN_PASSWORD_LEN = 12


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def hash_password(password: str) -> str:
    if len(password) < MIN_PASSWORD_LEN:
        raise ValueError(f"password must be at least {MIN_PASSWORD_LEN} characters")
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P,
                        maxmem=128 * 1024 * 1024)  # fmt: skip
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(dk)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, dk = stored.split("$")
        calc = hashlib.scrypt(password.encode(), salt=_unb64(salt), n=int(n), r=int(r), p=int(p),
                              maxmem=128 * 1024 * 1024)  # fmt: skip
        return hmac.compare_digest(calc, _unb64(dk))
    except (ValueError, TypeError):
        return False


class SessionSigner:
    """Stateless signed cookies. The key lives in the data volume and never leaves it."""

    def __init__(self, data_dir: str | Path):
        p = Path(data_dir) / "secret.key"
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists():
            p.write_bytes(os.urandom(32))
            try:
                p.chmod(0o600)
            except OSError:
                pass
        self._key = p.read_bytes()

    def issue(self, username: str, hours: int) -> tuple[str, str]:
        csrf = secrets.token_urlsafe(24)
        body = _b64(json.dumps({"u": username, "exp": int(time.time()) + hours * 3600,
                                "csrf": csrf}).encode())  # fmt: skip
        sig = _b64(hmac.new(self._key, body.encode(), hashlib.sha256).digest())
        return f"{body}.{sig}", csrf

    def read(self, cookie: str | None) -> dict | None:
        if not cookie or "." not in cookie:
            return None
        body, sig = cookie.rsplit(".", 1)
        good = _b64(hmac.new(self._key, body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        try:
            data = json.loads(_unb64(body))
        except ValueError:
            return None
        return data if data.get("exp", 0) > time.time() else None


class LoginThrottle:
    """Exponential lockout per (client ip, username): 5 failures, then 30s doubling to 15min."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._fails: dict[tuple[str, str], tuple[int, float]] = {}

    def blocked_for(self, ip: str, user: str) -> int:
        with self._lock:
            n, until = self._fails.get((ip, user.lower()), (0, 0.0))
            return max(0, int(until - time.time())) if n >= 5 else 0

    def fail(self, ip: str, user: str) -> None:
        with self._lock:
            n, _ = self._fails.get((ip, user.lower()), (0, 0.0))
            n += 1
            delay = min(30 * 2 ** max(0, n - 5), 900) if n >= 5 else 0
            self._fails[(ip, user.lower())] = (n, time.time() + delay)

    def ok(self, ip: str, user: str) -> None:
        with self._lock:
            self._fails.pop((ip, user.lower()), None)


def network_allowed(client_ip: str | None, networks: list[str]) -> bool:
    if not client_ip:
        return False
    try:
        ip = ipaddress.ip_address(client_ip.split("%")[0])
        if getattr(ip, "ipv4_mapped", None):
            ip = ip.ipv4_mapped  # type: ignore[assignment]
        return any(ip in ipaddress.ip_network(n, strict=False) for n in networks)
    except ValueError:
        return False
