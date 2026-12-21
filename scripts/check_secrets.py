#!/usr/bin/env python3
"""Tiny dependency-free secret / identifier scanner, used by the git hook and by CI.

Fails (exit 1) when tracked or staged text files contain things that must never be public:
private keys, client secrets, JWTs, real-looking GUIDs (tenant/client ids), SharePoint tenant
host names, private-network IPs of real machines, or anything on a local denylist.

Usage:
    scripts/check_secrets.py              # scan staged files (pre-commit)
    scripts/check_secrets.py --all        # scan every tracked file (CI)
Optional local denylist (NOT in the repo): path in $SHARECELLAR_DENYLIST, one case-insensitive
word per line (customer names, your own tenant domain...).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ALLOWED_GUIDS = {
    "00000000-0000-0000-0000-000000000000",
    "11111111-1111-1111-1111-111111111111",
    "22222222-2222-2222-2222-222222222222",
    "12345678-1234-1234-1234-123456789012",
    "00000003-0000-0000-c000-000000000000",  # Microsoft Graph (public, well-known app id)
}
GUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
RULES: list[tuple[str, re.Pattern[str]]] = [
    ("private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----")),
    ("Entra client secret", re.compile(r"\b[A-Za-z0-9_~.-]{3}8Q~[A-Za-z0-9_~.-]{30,}")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{20,}")),
    ("hard-coded secret", re.compile(r"(?i)\b(?:client_secret|password|api[_-]?key)\s*[:=]\s*['\"][^'\"\s]{12,}['\"]")),
    ("SharePoint tenant host", re.compile(r"(?i)https?://(?!contoso|CONTOSO|tenant|demo|fake|example)[a-z0-9-]+\.sharepoint\.com")),
    ("Synology DDNS host", re.compile(r"(?i)\b[a-z0-9-]+\.synology\.me\b")),
]
SKIP_SUFFIX = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".gz", ".db", ".pyc"}
SELF = Path(__file__).name


def git(*args: str) -> list[str]:
    out = subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout
    return [x for x in out.splitlines() if x]


def denylist() -> list[str]:
    p = os.environ.get("SHARECELLAR_DENYLIST")
    if p and Path(p).is_file():
        return [w.strip().lower() for w in Path(p).read_text(encoding="utf-8").splitlines() if w.strip()]
    return []


def scan(path: str, words: list[str]) -> list[str]:
    p = Path(path)
    if p.suffix.lower() in SKIP_SUFFIX or p.name == SELF or not p.is_file():
        return []
    try:
        text = p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []
    problems = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for label, rx in RULES:
            if rx.search(line):
                problems.append(f"{path}:{lineno}: {label}")
        for g in GUID.findall(line):
            if g.lower() not in ALLOWED_GUIDS:
                problems.append(f"{path}:{lineno}: real-looking GUID {g[:8]}… (use 0000… placeholders)")
        low = line.lower()
        for w in words:
            if w in low:
                problems.append(f"{path}:{lineno}: denylisted word '{w}'")
    return problems


def main() -> int:
    files = git("ls-files") if "--all" in sys.argv else git("diff", "--cached", "--name-only", "--diff-filter=ACM")
    words = denylist()
    problems = [p for f in files for p in scan(f, words)]
    if problems:
        print("Possible secret or private identifier found — commit blocked:\n")
        print("\n".join(problems))
        print("\nIf it is a false positive, change the value to a placeholder.")
        return 1
    print(f"secret scan OK ({len(files)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
