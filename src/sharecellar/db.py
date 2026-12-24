"""SQLite state: inventory, archive catalog (per-file state machine), rules, runs, users."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS libraries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  site_url TEXT NOT NULL,
  site_id TEXT,
  site_name TEXT,
  name TEXT NOT NULL,
  drive_id TEXT,
  delta_link TEXT,
  last_sync TEXT,
  quota_used INTEGER,
  quota_total INTEGER,
  UNIQUE (site_url, name)
);

CREATE TABLE IF NOT EXISTS items (
  drive_id TEXT NOT NULL,
  item_id TEXT NOT NULL,
  library_id INTEGER NOT NULL REFERENCES libraries(id),
  parent_id TEXT,
  name TEXT NOT NULL,
  path TEXT NOT NULL DEFAULT '',
  is_folder INTEGER NOT NULL DEFAULT 0,
  is_root INTEGER NOT NULL DEFAULT 0,
  size INTEGER NOT NULL DEFAULT 0,
  created TEXT,
  modified TEXT,
  quickxor TEXT,
  etag TEXT,
  web_url TEXT,
  created_by TEXT,
  modified_by TEXT,
  checked_out INTEGER NOT NULL DEFAULT 0,
  child_count INTEGER,
  is_stub INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (drive_id, item_id)
);
CREATE INDEX IF NOT EXISTS ix_items_lib_path ON items (library_id, path);
CREATE INDEX IF NOT EXISTS ix_items_parent ON items (drive_id, parent_id);
CREATE INDEX IF NOT EXISTS ix_items_mod ON items (library_id, is_folder, modified);
CREATE INDEX IF NOT EXISTS ix_items_item ON items (item_id);

CREATE TABLE IF NOT EXISTS catalog (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  drive_id TEXT NOT NULL,
  item_id TEXT NOT NULL,
  library_id INTEGER NOT NULL REFERENCES libraries(id),
  parent_id TEXT,
  orig_path TEXT NOT NULL,
  name TEXT NOT NULL,
  state TEXT NOT NULL,
  size INTEGER,
  quickxor TEXT,
  etag TEXT,
  modified TEXT,
  created TEXT,
  rule TEXT,
  dest_rel_path TEXT,
  sidecar_rel_path TEXT,
  part_path TEXT,
  stub_item_id TEXT,
  stub_name TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  error TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  archived_at TEXT,
  restored_at TEXT,
  run_id INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_catalog_item ON catalog (drive_id, item_id);
CREATE INDEX IF NOT EXISTS ix_catalog_state ON catalog (state);
CREATE INDEX IF NOT EXISTS ix_catalog_stub ON catalog (stub_item_id);
CREATE INDEX IF NOT EXISTS ix_catalog_path ON catalog (library_id, orig_path);

CREATE TABLE IF NOT EXISTS rules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  library_id INTEGER NOT NULL REFERENCES libraries(id),
  path TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('never', 'always', 'retention')),
  value TEXT,
  note TEXT,
  created_by TEXT,
  created_at TEXT NOT NULL,
  item_id TEXT,  -- the rule follows this item when it is renamed or moved
  UNIQUE (library_id, path, kind)
);

CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  mode TEXT NOT NULL,
  trigger TEXT,
  status TEXT NOT NULL,
  candidates INTEGER NOT NULL DEFAULT 0,
  archived INTEGER NOT NULL DEFAULT 0,
  errors INTEGER NOT NULL DEFAULT 0,
  skipped INTEGER NOT NULL DEFAULT 0,
  bytes_archived INTEGER NOT NULL DEFAULT 0,
  note TEXT
);

CREATE TABLE IF NOT EXISTS plans (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  candidates INTEGER NOT NULL,
  total_bytes INTEGER NOT NULL,
  confirmed_at TEXT,
  confirmed_by TEXT
);

CREATE TABLE IF NOT EXISTS detected (
  drive_id TEXT NOT NULL,
  item_id TEXT NOT NULL,
  etag TEXT NOT NULL,
  first_seen TEXT NOT NULL,
  PRIMARY KEY (drive_id, item_id, etag)
);

CREATE TABLE IF NOT EXISTS users (
  username TEXT PRIMARY KEY,
  pw_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'admin',
  created_at TEXT NOT NULL,
  last_login TEXT
);

CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL CHECK (kind IN ('archive', 'restore')),
  drive_id TEXT,
  item_id TEXT,
  catalog_id INTEGER,
  state TEXT NOT NULL DEFAULT 'queued',
  requested_by TEXT,
  created_at TEXT NOT NULL,
  finished_at TEXT,
  result TEXT
);
"""


def _change_counter() -> str:
    """Triggers that bump meta 'gen' whenever the inventory, the rules or the catalogue change.

    The web interface keeps costly results until this number moves. The catalogue's NAS
    bookkeeping (nas_*) is left out: it does not change what is old enough to archive.
    """
    sql = ["INSERT OR IGNORE INTO meta(key, value) VALUES ('gen', '0');"]
    watched = {
        "items": ("INSERT", "UPDATE", "DELETE"),
        "rules": ("INSERT", "UPDATE", "DELETE"),
        "catalog": (
            "INSERT",
            "UPDATE OF state, orig_path, restored_at, restored_item_id, stub_item_id",
            "DELETE",
        ),
    }
    for table, events in watched.items():
        for event in events:
            sql.append(
                f"CREATE TRIGGER IF NOT EXISTS gen_{table}_{event.split()[0].lower()} "
                f"AFTER {event} ON {table} BEGIN "
                "UPDATE meta SET value = CAST(value AS INTEGER) + 1 WHERE key = 'gen'; END;"
            )
    return "\n".join(sql)


class Database:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self._local = threading.local()
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        else:  # in-memory DBs are per-connection; share one for tests
            self._shared = self._connect()
        with self.tx() as c:
            c.executescript(SCHEMA)
            self._migrate(c)
            c.executescript(_change_counter())
            c.execute(
                "INSERT OR IGNORE INTO meta(key, value) VALUES ('schema_version', ?)",
                (str(SCHEMA_VERSION),),
            )

    @staticmethod
    def _migrate(c: sqlite3.Connection) -> None:
        """Additive migrations for databases created by an older version."""
        have = {r[1] for r in c.execute("PRAGMA table_info(catalog)")}
        for col, decl in (
            ("nas_state", "TEXT"),  # NULL | 'modified' | 'missing' (work done on the NAS copy)
            ("nas_mtime", "REAL"),
            ("nas_size", "INTEGER"),
            ("nas_quickxor", "TEXT"),
            ("nas_seen_at", "TEXT"),
        ):
            if col not in have:
                c.execute(f"ALTER TABLE catalog ADD COLUMN {col} {decl}")  # noqa: S608
        if "restored_item_id" not in have:
            c.execute("ALTER TABLE catalog ADD COLUMN restored_item_id TEXT")
        if "scope" not in {r[1] for r in c.execute("PRAGMA table_info(plans)")}:
            c.execute("ALTER TABLE plans ADD COLUMN scope TEXT")
        if "item_id" not in {r[1] for r in c.execute("PRAGMA table_info(rules)")}:
            # SQLite cannot widen a CHECK: rebuild the table (its triggers are recreated after)
            c.execute("ALTER TABLE rules RENAME TO rules_old")
            c.execute(SCHEMA[SCHEMA.index("CREATE TABLE IF NOT EXISTS rules") :].split(";")[0])
            c.execute(
                "INSERT INTO rules(id,library_id,path,kind,value,note,created_by,created_at) "
                "SELECT id,library_id,path,kind,value,note,created_by,created_at FROM rules_old"
            )
            c.execute("DROP TABLE rules_old")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA synchronous=FULL")  # a crash must never lose a state transition
        return conn

    @property
    def conn(self) -> sqlite3.Connection:
        if self.path == ":memory:":
            return self._shared
        c = getattr(self._local, "conn", None)
        if c is None:
            c = self._local.conn = self._connect()
        return c

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        c = self.conn
        try:
            c.execute("BEGIN IMMEDIATE") if not c.in_transaction else None
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise

    # ---------------------------------------------------------------- helpers
    def query(self, sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        return self.conn.execute(sql, tuple(params)).fetchall()

    def one(self, sql: str, params: Iterable[Any] = ()) -> sqlite3.Row | None:
        return self.conn.execute(sql, tuple(params)).fetchone()

    def execute(self, sql: str, params: Iterable[Any] = ()) -> int:
        with self.tx() as c:
            return c.execute(sql, tuple(params)).rowcount

    def insert(self, sql: str, params: Iterable[Any] = ()) -> int:
        with self.tx() as c:
            return int(c.execute(sql, tuple(params)).lastrowid or 0)

    def get_meta(self, key: str, default: str | None = None) -> str | None:
        row = self.one("SELECT value FROM meta WHERE key=?", (key,))
        return row["value"] if row else default

    def set_meta(self, key: str, value: str) -> None:
        self.execute(
            "INSERT INTO meta(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )

    def close(self) -> None:
        c = getattr(self._local, "conn", None)
        if c is not None:
            c.close()
            self._local.conn = None
