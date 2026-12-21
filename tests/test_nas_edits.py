"""People work on archived files directly on the NAS: detect it, then push it back."""

from __future__ import annotations

import os
import time
from datetime import timedelta
from pathlib import Path

import pytest

from sharecellar.config import AppConfig
from sharecellar.engine import nasedits
from sharecellar.engine.restore import RestoreError, restore
from sharecellar.util import parse_iso, utcnow

from .conftest import Env, make_config

OLD = "Clients/contrat 2019.docx"
OTHER = "Archives/vieux.pdf"


def _row(env: Env, path: str = OLD):
    return env.db.one("SELECT * FROM catalog WHERE orig_path=?", (path,))


def _nas_file(env: Env, path: str = OLD) -> Path:
    return Path(env.cfg.destination.root) / _row(env, path)["dest_rel_path"]


def _edit_on_nas(env: Env, path: str = OLD, payload: bytes = b"edited on the NAS", age_min=0):
    f = _nas_file(env, path)
    f.write_bytes(payload)
    t = time.time() - age_min * 60
    os.utime(f, (t, t))


@pytest.fixture
def archived(env: Env) -> Env:
    env.confirm_deletions()
    env.archiver("live").run()
    assert _row(env)["state"] == "archived"
    return env


def test_untouched_archive_is_clean(archived: Env):
    counts = nasedits.scan(archived.cfg, archived.db, archived.audit)
    assert counts["checked"] == 2 and counts["modified"] == 0 and counts["missing"] == 0
    assert _row(archived)["nas_state"] is None
    assert not [a for a in archived.actions() if a.startswith("nas_")]


def test_edit_is_detected_and_journaled_once(archived: Env):
    _edit_on_nas(archived)
    counts = nasedits.scan(archived.cfg, archived.db, archived.audit)
    assert counts["modified"] == 1
    row = _row(archived)
    assert row["nas_state"] == "modified" and row["nas_quickxor"] != row["quickxor"]
    nasedits.scan(archived.cfg, archived.db, archived.audit)  # unchanged since: no new line
    assert archived.actions().count("nas_modified") == 1
    ok, _, _ = archived.audit.verify()
    assert ok


def test_touch_without_change_is_ignored(archived: Env):
    f = _nas_file(archived)
    t = time.time() + 5000
    os.utime(f, (t, t))  # date differs, content identical
    counts = nasedits.scan(archived.cfg, archived.db, archived.audit)
    assert counts["modified"] == 0 and _row(archived)["nas_state"] is None


def test_undoing_the_edit_clears_the_flag(archived: Env):
    original = _nas_file(archived).read_bytes()
    stat = _nas_file(archived).stat()
    _edit_on_nas(archived)
    nasedits.scan(archived.cfg, archived.db, archived.audit)
    assert _row(archived)["nas_state"] == "modified"
    _nas_file(archived).write_bytes(original)
    os.utime(_nas_file(archived), (stat.st_atime, stat.st_mtime))
    nasedits.scan(archived.cfg, archived.db, archived.audit)
    assert _row(archived)["nas_state"] is None


def test_missing_file_is_flagged_not_acted_on(archived: Env):
    _nas_file(archived).unlink()
    counts = nasedits.scan(archived.cfg, archived.db, archived.audit)
    assert counts["missing"] == 1 and _row(archived)["nas_state"] == "missing"
    assert "nas_missing" in archived.actions()
    assert _row(archived)["state"] == "archived"  # nothing destructive happens by itself


def test_plain_restore_still_refuses_an_edited_file(archived: Env):
    _edit_on_nas(archived)
    with pytest.raises(RestoreError, match="corrompue"):
        restore(archived.cfg, archived.db, archived.graph, archived.audit, _row(archived)["id"])


def test_push_nas_version_puts_the_edit_back_with_its_real_date(archived: Env):
    payload = b"edited on the NAS, version 2"
    _edit_on_nas(archived, payload=payload, age_min=10)
    nasedits.scan(archived.cfg, archived.db, archived.audit)
    cid = _row(archived)["id"]
    res = restore(
        archived.cfg, archived.db, archived.graph, archived.audit, cid, use_nas_version=True
    )
    node = archived.graph.node(archived.drive, OLD)
    assert node.content == payload and res["path"] == OLD
    assert not archived.graph.exists(archived.drive, "Clients/contrat 2019.docx (archivé).url")
    assert _row(archived)["state"] == "restored" and _row(archived)["nas_state"] is None
    age = utcnow() - parse_iso(node.modified)
    assert timedelta(minutes=5) < age < timedelta(minutes=30)  # dated when it was really edited
    assert any("modifié sur le NAS" in (r.get("detail") or "") for r in archived.audit.tail(20))
    # it is active again: the next run must not archive it back
    archived.archiver("live").run()
    assert archived.graph.exists(archived.drive, OLD)


def _auto_env(archived: Env, settle: int = 30) -> AppConfig:
    data = make_config(Path(archived.cfg.data_dir).parent)
    data["nas_edits"] = {"mode": "auto", "settle_minutes": settle}
    data["defaults"]["mode"] = "live"
    return AppConfig.model_validate(data)


def test_auto_mode_waits_for_the_file_to_settle(archived: Env):
    cfg = _auto_env(archived)
    archived.graph.read_only = False
    _edit_on_nas(archived, age_min=1)  # still being worked on
    nasedits.scan(cfg, archived.db, archived.audit)
    out = nasedits.promote_due(cfg, archived.db, archived.graph, archived.audit)
    assert out == {"promoted": 0, "waiting": 1, "failed": 0}
    assert not archived.graph.exists(archived.drive, OLD)

    _edit_on_nas(archived, age_min=45)  # left alone long enough
    nasedits.scan(cfg, archived.db, archived.audit)
    out = nasedits.promote_due(cfg, archived.db, archived.graph, archived.audit)
    assert out["promoted"] == 1
    assert archived.graph.node(archived.drive, OLD).content == b"edited on the NAS"


def test_manual_mode_never_pushes_by_itself(archived: Env):
    _edit_on_nas(archived, age_min=500)
    nasedits.scan(archived.cfg, archived.db, archived.audit)
    archived.graph.read_only = False
    out = nasedits.promote_due(archived.cfg, archived.db, archived.graph, archived.audit)
    assert out["promoted"] == 0 and _row(archived)["state"] == "archived"


def test_auto_mode_does_nothing_with_a_read_only_client(archived: Env):
    cfg = _auto_env(archived)
    _edit_on_nas(archived, age_min=500)
    nasedits.scan(cfg, archived.db, archived.audit)
    archived.graph.read_only = True
    assert nasedits.promote_due(cfg, archived.db, archived.graph, archived.audit)["promoted"] == 0


def test_auto_mode_gives_up_after_repeated_failures(archived: Env):
    cfg = _auto_env(archived)
    archived.graph.read_only = False
    _edit_on_nas(archived, age_min=500)
    nasedits.scan(cfg, archived.db, archived.audit)
    # an unrelated file with different content already sits at the original location
    archived.graph.add_file(archived.drive, OLD, b"someone recreated it", modified=utcnow())
    for _ in range(5):
        nasedits.promote_due(cfg, archived.db, archived.graph, archived.audit)
    row = _row(archived)
    assert row["attempts"] == nasedits.MAX_AUTO_ATTEMPTS and "existe déjà" in row["error"]
    assert row["state"] == "archived"  # nothing lost; a person has to decide
