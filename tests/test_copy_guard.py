"""SharePoint never loses a file whose NAS copy is gone or has changed, and passes do not overlap."""

from __future__ import annotations

from pathlib import Path

from sharecellar.graph.api import GraphError
from sharecellar.runlock import RunLock

from .conftest import Env

DOC = "Clients/contrat 2019.docx"


def _pilot(env: Env) -> Path:
    env.archiver(mode="copy").run()
    row = env.db.one("SELECT * FROM catalog WHERE orig_path=?", (DOC,))
    assert row["state"] == "stored" and env.graph.exists(env.drive, DOC)
    return env.tmp / "archive" / row["dest_rel_path"]


def _go_live(env: Env) -> None:
    a = env.archiver(mode="live")
    env.confirm_deletions()
    a.run()


def test_copies_erased_after_a_pilot_are_made_again_before_any_deletion(env: Env):
    copy = _pilot(env)
    content = copy.read_bytes()
    copy.unlink()
    _go_live(env)
    assert copy.read_bytes() == content
    assert not env.graph.exists(env.drive, DOC)
    mine = [r["action"] for r in reversed(env.audit.tail(10_000)) if r.get("path") == DOC]
    assert mine.index("nas_missing") < mine.index("deleted")


def test_a_copy_changed_on_the_nas_is_kept_aside_and_a_fresh_one_is_made(env: Env):
    copy = _pilot(env)
    content = copy.read_bytes()
    edited = bytes([content[0] ^ 1]) + content[1:]  # same size: only the hash can tell
    copy.write_bytes(edited)
    _go_live(env)
    assert copy.read_bytes() == content
    aside = copy.with_name(f"{copy.stem} (modifié sur le NAS){copy.suffix}")
    assert aside.read_bytes() == edited
    assert not env.graph.exists(env.drive, DOC)


def test_copy_mode_makes_a_missing_copy_again(env: Env):
    copy = _pilot(env)
    copy.unlink()
    env.archiver(mode="copy").run()
    assert copy.is_file() and env.graph.exists(env.drive, DOC)


def test_nothing_is_deleted_if_the_copy_cannot_be_made_again(env: Env):
    copy = _pilot(env)
    copy.unlink()

    def broken(*_a, **_k):
        raise OSError("réseau coupé")

    env.graph.read_range = broken
    _go_live(env)
    assert env.graph.exists(env.drive, DOC) and not copy.exists()


def test_only_one_pass_at_a_time_across_processes(tmp_path: Path):
    web, cli = RunLock(tmp_path / "run.lock"), RunLock(tmp_path / "run.lock")
    assert not cli.locked()
    with web:
        assert cli.locked()
        assert cli.acquire(blocking=False) is False
    assert cli.acquire(blocking=False) is True
    assert web.locked()
    cli.release()
    assert not web.locked()


def test_a_file_that_shrinks_while_being_read_is_retried_cleanly(env: Env):
    real = env.graph.read_range

    def shorter(drive_id, item_id, start, end):
        """SharePoint rewrites the file: fewer bytes than announced, then "out of range"."""
        yield from real(drive_id, item_id, start, end - 10)
        raise GraphError(416, "invalidRange", "")

    env.graph.read_range = shorter
    env.archiver(mode="copy").run()
    row = env.db.one("SELECT * FROM catalog WHERE orig_path=?", (DOC,))
    assert row["state"] == "detected" and "raccourci" in row["error"]
    assert not list((env.tmp / "archive" / ".sharecellar" / "tmp").iterdir())

    env.graph.read_range = real
    _pilot(env)
