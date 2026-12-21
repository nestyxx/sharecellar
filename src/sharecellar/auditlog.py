"""Permanent, append-only audit journal (JSONL + human-readable log).

The tool never rotates, truncates or deletes these files. Every JSONL line carries a ``chain``
value — SHA-256 over the previous chain value and the line body — so any later edit or removal
of a line is detectable with ``sharecellar audit-verify``.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path
from typing import Any

from .util import iso, utcnow

ACTIONS = {
    "detected", "copied", "verified", "deleted", "stub_created", "restored", "error",
    "nas_modified", "nas_missing",
}  # fmt: skip
# "skipped:<reason>" and "event:<name>" (runs, rules, logins, emergency stop...) are also valid.

GENESIS = "0" * 64


class AuditLog:
    def __init__(self, directory: str | Path):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.jsonl = self.dir / "audit.jsonl"
        self.text = self.dir / "audit.log"
        self._lock = threading.Lock()
        self._last = self._read_last_chain()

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
            with open(self.text, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(self._human(rec) + "\n")
                fh.flush()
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

    @staticmethod
    def _human(r: dict[str, Any]) -> str:
        where = "/".join(x for x in (r["site"], r["library"], r["path"]) if x)
        extra = f" — {r['detail']}" if r.get("detail") else ""
        size = f" [{r['size']} B]" if r.get("size") is not None else ""
        return f"{r['ts']} run={r['run']} {r['mode'] or '-'} {r['action']:<24} {where}{size}{extra}"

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
