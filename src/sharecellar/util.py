"""Small helpers: durations, time, glob matching, path mapping."""

from __future__ import annotations

import calendar
import fnmatch
import hashlib
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

# ---------------------------------------------------------------- time


def utcnow() -> datetime:
    return datetime.now(UTC)


def local_now() -> datetime:
    """Now in the container's time zone (TZ): the schedule is written in local time."""
    return datetime.now().astimezone()


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    value = value.strip()
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


# ---------------------------------------------------------------- durations

_DUR_RE = re.compile(r"^\s*(\d+)\s*([ymd])\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class Retention:
    """A calendar duration such as ``3y``, ``18m`` or ``90d``."""

    years: int = 0
    months: int = 0
    days: int = 0

    @classmethod
    def parse(cls, text: str) -> Retention:
        m = _DUR_RE.match(str(text))
        if not m:
            raise ValueError(f"durée invalide {text!r} (attendu par exemple 90d, 18m, 3y)")
        n, unit = int(m.group(1)), m.group(2).lower()
        if n <= 0:
            raise ValueError("la durée doit être positive")
        return cls(**{"y": {"years": n}, "m": {"months": n}, "d": {"days": n}}[unit])

    def __str__(self) -> str:
        if self.years:
            return f"{self.years}y"
        if self.months:
            return f"{self.months}m"
        return f"{self.days}d"

    def label(self) -> str:
        """For humans: "5 ans", "18 mois", "90 jours"."""
        if self.years:
            return f"{self.years} an{'s' if self.years > 1 else ''}"
        if self.months:
            return f"{self.months} mois"
        return f"{self.days} jour{'s' if self.days > 1 else ''}"

    def cutoff(self, now: datetime) -> datetime:
        """Return ``now`` minus this duration; files modified before it are old enough."""
        total_months = self.years * 12 + self.months
        year, month = now.year, now.month - total_months
        while month <= 0:
            month += 12
            year -= 1
        day = min(now.day, calendar.monthrange(year, month)[1])
        return now.replace(year=year, month=month, day=day) - timedelta(days=self.days)


# ---------------------------------------------------------------- globs


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Translate a gitignore-like glob (``**`` crosses folders) to a regex.

    Patterns without ``/`` match the file name anywhere in the tree. Matching is
    case-insensitive (SharePoint is).
    """
    pat = pattern.replace("\\", "/")
    anywhere = "/" not in pat
    out = []
    i = 0
    while i < len(pat):
        c = pat[i]
        if c == "*":
            if pat[i : i + 2] == "**":
                i += 2
                if pat[i : i + 1] == "/":
                    i += 1
                    out.append("(?:.*/)?")
                else:
                    out.append(".*")
                continue
            out.append("[^/]*")
        elif c == "?":
            out.append("[^/]")
        else:
            out.append(re.escape(c))
        i += 1
    body = "".join(out)
    if anywhere:
        body = f"(?:.*/)?{body}"
    return re.compile(f"^{body}$", re.IGNORECASE)


class GlobSet:
    def __init__(self, patterns: list[str]):
        self.patterns = list(patterns)
        self._compiled = [glob_to_regex(p) for p in patterns]

    def match(self, path: str) -> str | None:
        """Return the first matching pattern (path is library-relative, ``/`` separated)."""
        p = path.strip("/")
        for pat, rx in zip(self.patterns, self._compiled, strict=True):
            if rx.match(p):
                return pat
        return None


def fnmatch_any(name: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(name.lower(), p.lower()) for p in patterns)


# ---------------------------------------------------------------- path mapping

_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}  # fmt: skip


def _truncate_utf8(text: str, max_bytes: int) -> str:
    raw = text.encode("utf-8")
    if len(raw) <= max_bytes:
        return text
    return raw[:max_bytes].decode("utf-8", errors="ignore")


def sanitize_segment(name: str, max_bytes: int = 200) -> str:
    """Make one path component safe on SMB / ext4 / Btrfs while keeping it recognisable."""
    s = unicodedata.normalize("NFC", name)
    s = _FORBIDDEN.sub("_", s).rstrip(" .")
    s = s.lstrip(" ") or "_"
    if s.split(".")[0].upper() in _RESERVED:
        s = "_" + s
    if len(s.encode("utf-8")) > max_bytes:
        stem, dot, ext = s.rpartition(".")
        if dot and 0 < len(ext) <= 10:
            keep = max_bytes - len(ext.encode("utf-8")) - 1 - 9
            digest = hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
            s = f"{_truncate_utf8(stem, max(keep, 1))}~{digest}.{ext}"
        else:
            digest = hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
            s = f"{_truncate_utf8(s, max_bytes - 9)}~{digest}"
    return s


def map_relative_path(parts: list[str], max_total: int = 240) -> list[str]:
    """Sanitise every component and keep the whole path under ``max_total`` characters.

    240 keeps UNC paths usable in Windows Explorer (MAX_PATH is 260). If still too long, the
    longest folder components are shortened with a stable hash suffix.
    """
    out = [sanitize_segment(p) for p in parts]

    def total() -> int:
        return sum(len(p) for p in out) + len(out) - 1

    guard = 0
    while total() > max_total and guard < 200:
        guard += 1
        idx = max(range(len(out) - 1), key=lambda i: len(out[i]), default=None)
        if idx is None or len(out[idx]) <= 12:
            # shorten the file name itself as a last resort
            last = out[-1]
            if len(last) <= 24:
                break
            out[-1] = sanitize_segment(last, max_bytes=max(24, len(last) - 20))
            continue
        seg = out[idx]
        digest = hashlib.sha1(seg.encode("utf-8")).hexdigest()[:6]
        out[idx] = f"{seg[: max(6, len(seg) // 2)]}~{digest}"
    return out


def slugify(text: str) -> str:
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-._")
    return s or "x"


def folder_name(text: str) -> str:
    """A readable NAS folder name from a SharePoint name: keeps accents and spaces, drops what NAS/Windows refuse."""
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", text).strip(" .-")
    return re.sub(r"\s+", " ", s) or "x"


def human_size(n: float) -> str:
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if abs(n) < 1024 or unit == "To":
            return f"{n:.0f} {unit}" if unit == "o" else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024
    return f"{n:.1f} To".replace(".", ",")
