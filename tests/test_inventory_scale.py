"""Regression: recompute_paths must stay linear (it once scanned the whole table per row)."""

from __future__ import annotations

import time

from sharecellar.db import Database
from sharecellar.engine.inventory import Library, recompute_paths


def _db_with_tree(tmp_path, folders: int, files_per_folder: int) -> tuple[Database, Library]:
    db = Database(tmp_path / "s.db")
    db.execute("INSERT INTO libraries (site_url, name, drive_id) VALUES ('s', 'Docs', 'd')")
    lib = Library(1, "s", "S", "Docs", "d", None, None)  # type: ignore[arg-type]
    rows = [("d", "root", 1, None, "root", 1, 1)]
    for f in range(folders):
        rows.append(("d", f"f{f}", 1, "root", f"folder{f}", 1, 0))
        for i in range(files_per_folder):
            rows.append(("d", f"f{f}-{i}", 1, f"f{f}", f"file{i}.txt", 0, 0))
    with db.tx() as c:
        c.executemany(
            "INSERT INTO items (drive_id, item_id, library_id, parent_id, name, is_folder, "
            "is_root) VALUES (?,?,?,?,?,?,?)",
            rows,
        )
    return db, lib


def test_recompute_paths_is_correct(tmp_path):
    db, lib = _db_with_tree(tmp_path, 3, 2)
    recompute_paths(db, lib)
    assert db.one("SELECT path FROM items WHERE item_id='f1-0'")["path"] == "folder1/file0.txt"
    assert db.one("SELECT path FROM items WHERE item_id='f2'")["path"] == "folder2"


def test_recompute_paths_scales_linearly(tmp_path):
    db, lib = _db_with_tree(tmp_path, 400, 100)  # 40 400 items: quadratic would take minutes
    t0 = time.monotonic()
    recompute_paths(db, lib)
    assert time.monotonic() - t0 < 10
    assert db.one("SELECT path FROM items WHERE item_id='f399-99'")["path"] == (
        "folder399/file99.txt"
    )
