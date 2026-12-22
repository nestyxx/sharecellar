"""End-to-end tests of the archiving pipeline against the in-memory Graph double."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sharecellar.engine import planner
from sharecellar.engine.inventory import ensure_libraries, sync_library
from sharecellar.engine.restore import RestoreError, find_catalog, restore
from sharecellar.graph.api import ReadOnlyViolation
from sharecellar.quickxorhash import quickxor_file

from .conftest import Crash, Env

OLD = "Clients/contrat 2019.docx"
OLDER = "Archives/vieux.pdf"


def _catalog(env: Env, path: str):
    return env.db.one("SELECT * FROM catalog WHERE orig_path=?", (path,))


def _archive_file(env: Env, path: str) -> Path:
    return Path(env.cfg.destination.root) / _catalog(env, path)["dest_rel_path"]


def _sidecar(env: Env, path: str) -> Path:
    return Path(env.cfg.destination.root) / _catalog(env, path)["sidecar_rel_path"]


# ------------------------------------------------------------------ dry-run
def test_dry_run_detects_but_touches_nothing(env: Env):
    a = env.archiver()  # default mode: dry-run
    assert a.mode == "dry-run" and env.graph.read_only
    a.run()
    assert env.graph.writes == []
    assert not Path(env.cfg.destination.root).exists()
    assert env.db.query("SELECT 1 FROM catalog") == []
    detected = [r["path"] for r in env.audit.tail() if r["action"] == "detected"]
    # old files found; recent file, *.one and Modèles/** excluded
    assert sorted(detected) == sorted([OLD, OLDER])
    n_before = len(env.actions())
    env.archiver().run()  # second night: same files, no per-file journal spam
    assert len(env.actions()) == n_before
    events = [r["action"] for r in env.audit.tail(10_000) if r["action"].startswith("event:")]
    assert events.count("event:run_started") == 2 and events.count("event:run_finished") == 2


def test_read_only_client_blocks_every_write(env: Env):
    env.graph.read_only = True
    with pytest.raises(ReadOnlyViolation):
        env.graph.delete_item(env.drive, "x", None, True)
    with pytest.raises(ReadOnlyViolation):
        env.graph.upload(env.drive, "x", "n", b"")


# ----------------------------------------------------------- copy (pilot) mode
def test_copy_mode_copies_and_verifies_but_never_writes_to_sharepoint(env: Env):
    env.archiver("copy").run()
    assert env.graph.writes == []
    for p in (OLD, OLDER):
        row = _catalog(env, p)
        assert row["state"] == "stored"
        f = _archive_file(env, p)
        assert quickxor_file(str(f)) == row["quickxor"]
        assert (Path(env.cfg.destination.root) / row["sidecar_rel_path"]).is_file()
    assert env.graph.exists(env.drive, OLD)
    acts = env.actions()
    assert "copied" in acts and "verified" in acts and "deleted" not in acts


# ----------------------------------------------------------------- live happy path
def test_live_archive_end_to_end_and_restore_identical(env: Env):
    before_used = env.graph.used_bytes(env.drive)
    original = env.graph.node(env.drive, OLD).content
    env.confirm_deletions()
    a = env.archiver("live")
    a.run()

    assert not env.graph.exists(env.drive, OLD)  # removed from SharePoint
    assert env.graph.exists(env.drive, "Clients/contrat 2019.docx (archivé).url")
    stub = env.graph.node(env.drive, "Clients/contrat 2019.docx (archivé).url").content.decode()
    assert "URL=file://NAS/Archives/Compta/Clients/contrat%202019.docx" in stub
    assert env.graph.used_bytes(env.drive) < before_used  # quota really went down
    assert env.graph.exists(env.drive, "Clients/devis récent.xlsx")  # recent file untouched
    assert env.graph.exists(env.drive, "notes.one")  # excluded by glob
    assert _catalog(env, OLD)["state"] == "archived"
    assert env.actions().count("deleted") == 2 and env.actions().count("stub_created") == 2
    ok, _, _ = env.audit.verify()
    assert ok

    side = json.loads(_sidecar(env, OLD).read_text(encoding="utf-8"))  # fmt: skip
    assert side["source"]["path"] == OLD and side["file"]["size"] == len(original)
    assert "liens de partage" in " ".join(side["not_preserved"])

    # stubs are never re-archived, even when old
    sync_library(env.cfg, env.db, env.graph, ensure_libraries(env.cfg, env.db, env.graph)[0])
    assert env.db.one("SELECT is_stub FROM items WHERE name LIKE '%(archivé).url'")["is_stub"] == 1

    # restore: byte-identical, stub removed, original dates back
    cid = _catalog(env, OLD)["id"]
    assert find_catalog(env.db, env.cfg, str(cid))["id"] == cid
    assert find_catalog(env.db, env.cfg, OLD)["id"] == cid
    assert find_catalog(env.db, env.cfg, "Documents/" + OLD)["id"] == cid
    restore(env.cfg, env.db, env.graph, env.audit, cid)
    assert env.graph.node(env.drive, OLD).content == original
    assert not env.graph.exists(env.drive, "Clients/contrat 2019.docx (archivé).url")
    assert _catalog(env, OLD)["state"] == "restored"
    assert "restored" in env.actions()
    # restored file keeps its old date but is not immediately re-archived
    env.archiver("live").run()
    assert env.graph.exists(env.drive, OLD)


def test_restore_refuses_in_read_only_and_on_corrupt_archive(env: Env):
    env.confirm_deletions()
    env.archiver("live").run()
    cid = _catalog(env, OLD)["id"]
    env.graph.read_only = True
    with pytest.raises(RestoreError, match="lecture seule"):
        restore(env.cfg, env.db, env.graph, env.audit, cid)
    env.graph.read_only = False
    f = _archive_file(env, OLD)
    f.write_bytes(f.read_bytes()[:-1] + b"X")
    with pytest.raises(RestoreError, match="corrompue"):
        restore(env.cfg, env.db, env.graph, env.audit, cid)


# ------------------------------------------------------------------- safety gates
def test_live_without_confirmation_never_deletes(env: Env):
    env.archiver("live").run()  # live, allow_deletions true, but first-run not confirmed
    assert env.graph.exists(env.drive, OLD)
    assert _catalog(env, OLD)["state"] == "stored"
    assert not any(w[0] == "delete_item" for w in env.graph.writes)


def test_allow_deletions_false_blocks_even_in_live(env: Env):
    env.confirm_deletions()
    env.archiver("live", safety__allow_deletions=False).run()
    assert env.graph.exists(env.drive, OLD) and env.graph.writes == []


def test_force_dry_run_env_overrides_live(env: Env, monkeypatch):
    monkeypatch.setenv("SHARECELLAR_FORCE_DRY_RUN", "1")
    env.confirm_deletions()
    env.archiver("live").run()
    assert env.graph.writes == [] and env.db.query("SELECT 1 FROM catalog") == []


def test_hash_mismatch_never_deletes(env: Env):
    env.confirm_deletions()
    real = env.graph.read_range

    def corrupt(drive, item, start, end):
        for i, block in enumerate(real(drive, item, start, end)):
            yield (b"\x00" + block[1:]) if i == 0 else block

    env.graph.read_range = corrupt  # type: ignore[method-assign]
    env.archiver("live").run()
    assert env.graph.exists(env.drive, OLD) and env.graph.exists(env.drive, OLDER)
    assert not any(w[0] == "delete_item" for w in env.graph.writes)
    assert "error" in env.actions() and "verified" not in env.actions()
    assert not list(Path(env.cfg.destination.root).rglob("*.part"))  # corrupt temp files removed


def test_file_modified_between_copy_and_delete_is_kept(env: Env):
    env.confirm_deletions()
    state = {"done": False}

    def edit_before_delete(*_):
        if not state["done"]:
            state["done"] = True
            env.graph.modify_file(env.drive, OLD, b"edited by a colleague")

    env.graph.hooks["child_by_name"] = lambda *a: None
    # the guard re-reads the item right before deleting: edit just before that read
    orig_get = env.graph.get_item
    seen = {"n": 0}

    def get_item(drive, item):
        seen["n"] += 1
        node = env.graph.node(drive, OLD)
        if item == node.id and env.db.one("SELECT 1 FROM catalog WHERE state='stored' AND item_id=?", (item,)):  # fmt: skip
            edit_before_delete()
        return orig_get(drive, item)

    env.graph.get_item = get_item  # type: ignore[method-assign]
    env.archiver("live").run()
    assert env.graph.exists(env.drive, OLD)
    assert env.graph.node(env.drive, OLD).content == b"edited by a colleague"
    assert "skipped:modified_during_archive" in env.actions()
    assert not _archive_file_exists(env, OLD)


def _archive_file_exists(env: Env, path: str) -> bool:
    return any(p for p in Path(env.cfg.destination.root).rglob("contrat 2019.docx*"))


def test_max_deletions_per_run(env: Env):
    env.confirm_deletions()
    env.archiver("live", defaults__max_deletions_per_run=1).run()
    remaining = [p for p in (OLD, OLDER) if env.graph.exists(env.drive, p)]
    assert len(remaining) == 1
    # next run finishes the job (the copy is already verified and waiting)
    env.archiver("live", defaults__max_deletions_per_run=1).run()
    assert not env.graph.exists(env.drive, OLD) and not env.graph.exists(env.drive, OLDER)


def test_kill_switch_stops_before_any_work(env: Env):
    env.confirm_deletions()
    Path(env.cfg.safety.kill_switch_file).write_text("stop")
    run_id = env.archiver("live").run()
    assert env.db.one("SELECT status FROM runs WHERE id=?", (run_id,))["status"] == "stopped"
    assert env.graph.writes == [] and env.db.query("SELECT 1 FROM catalog") == []


# -------------------------------------------------------------------- exclusions
def test_exclusions_pins_checkout_labels(env: Env):
    d = env.drive
    for name in ("pinned/a.pdf", "checked/b.pdf", "labeled/c.pdf", "unreadable/d.pdf"):
        env.graph.add_file(d, name, b"x" * 100, modified=env.graph.node(d, OLD).modified)
    env.graph.checkout(d, "checked/b.pdf")
    env.graph.node(d, "labeled/c.pdf").label = "Contrats 10 ans"
    env.graph.node(d, "unreadable/d.pdf").label_unreadable = True
    a = env.archiver("live")
    lib = ensure_libraries(env.cfg, env.db, env.graph)[0]
    sync_library(env.cfg, env.db, env.graph, lib)
    env.db.execute("INSERT INTO rules(library_id,path,kind,created_at) VALUES (?, 'pinned', 'never', 'now')", (lib.id,))  # fmt: skip
    env.confirm_deletions()
    a.run()
    for p in ("pinned/a.pdf", "checked/b.pdf", "labeled/c.pdf", "unreadable/d.pdf"):
        assert env.graph.exists(d, p), p
    acts = env.actions()
    assert "skipped:retention_label" in acts and "skipped:retention_label_unreadable" in acts
    assert not env.graph.exists(d, OLD)  # the normal files were still archived


def test_pin_inherits_to_children_and_custom_retention(env: Env):
    lib = ensure_libraries(env.cfg, env.db, env.graph)[0]
    sync_library(env.cfg, env.db, env.graph, lib)
    env.db.execute("INSERT INTO rules(library_id,path,kind,created_at) VALUES (?, 'Archives', 'never', 'now')", (lib.id,))  # fmt: skip
    env.db.execute("INSERT INTO rules(library_id,path,kind,value,created_at) VALUES (?, 'Clients', 'retention', '10y', 'now')", (lib.id,))  # fmt: skip
    plan = planner.build_plan(env.cfg, env.db, [lib])
    assert plan.candidates == []  # Archives pinned; Clients now needs 10 years
    assert plan.skipped["pinned"] == 2  # vieux.pdf + the template under it


# ---------------------------------------------------------------- crash recovery
@pytest.mark.parametrize("crash_after_blocks", [1, 5, 40])
def test_crash_mid_download_resumes_without_loss(env: Env, crash_after_blocks: int):
    env.confirm_deletions()
    count = {"n": 0}

    def boom(pos):
        count["n"] += 1
        if count["n"] == crash_after_blocks:
            raise Crash

    env.graph.hooks["read_block"] = boom
    with pytest.raises(Crash):
        env.archiver("live").run()
    assert env.graph.exists(env.drive, OLD) and env.graph.exists(env.drive, OLDER)  # nothing lost
    del env.graph.hooks["read_block"]
    env.archiver("live").run()  # new process, same state DB
    assert not env.graph.exists(env.drive, OLD) and not env.graph.exists(env.drive, OLDER)
    for p in (OLD, OLDER):
        assert quickxor_file(str(_archive_file(env, p))) == _catalog(env, p)["quickxor"]


def test_crash_between_delete_and_stub_recreates_stub(env: Env):
    env.confirm_deletions()

    def boom(*args):
        raise Crash

    env.graph.hooks["upload"] = boom
    with pytest.raises(Crash):
        env.archiver("live").run()
    assert not env.graph.exists(
        env.drive, OLDER
    )  # processed first (oldest): deleted, verified copy exists
    assert _catalog(env, OLDER)["state"] == "deleted"
    assert quickxor_file(str(_archive_file(env, OLDER))) == _catalog(env, OLDER)["quickxor"]
    del env.graph.hooks["upload"]
    env.archiver("live").run()
    assert env.graph.exists(env.drive, "Archives/vieux.pdf (archivé).url")
    assert _catalog(env, OLDER)["state"] == "archived"


def test_crash_after_move_before_sidecar_is_recovered(env: Env, monkeypatch):
    env.confirm_deletions()
    from sharecellar.engine import archiver as mod

    def boom(self, *a, **k):
        raise Crash

    monkeypatch.setattr(mod.Archiver, "_write_sidecar", boom)
    with pytest.raises(Crash):
        env.archiver("live").run()
    monkeypatch.undo()
    env.archiver("live").run()
    assert _catalog(env, OLD)["state"] == "archived"
    assert _sidecar(env, OLD).is_file()  # fmt: skip


def test_delta_is_incremental_and_survives_expired_token(env: Env):
    lib = ensure_libraries(env.cfg, env.db, env.graph)[0]
    first = sync_library(env.cfg, env.db, env.graph, lib)
    assert first["changed"] >= 6
    env.graph.add_file(env.drive, "new/file.txt", b"hi")
    second = sync_library(env.cfg, env.db, env.graph, lib)
    assert second["changed"] <= 3  # only the new file (+ its folder/root)
    env.graph.delta_expired = True
    sync_library(env.cfg, env.db, env.graph, lib)  # 410 -> full re-crawl, no crash
    assert env.db.one("SELECT 1 FROM items WHERE path='new/file.txt'")


def test_path_collision_gets_unique_name(env: Env):
    d = env.drive
    # same sanitised destination for two different items
    mod = env.graph.node(d, OLD).modified
    env.graph.add_file(d, "dup/a?b.txt", b"one", modified=mod)
    env.graph.add_file(d, "dup/a_b.txt", b"two", modified=mod)
    env.confirm_deletions()
    env.archiver("live").run()
    files = sorted(p.name for p in Path(env.cfg.destination.root).rglob("a_b*") if not p.name.endswith(".json"))  # fmt: skip
    assert len(files) == 2 and files[0] != files[1]


def test_a_file_checked_out_between_copy_and_delete_is_never_deleted(env: Env):
    env.archiver("copy").run()  # verified copies on the NAS, SharePoint untouched
    assert _catalog(env, OLD)["state"] == "stored"
    # flip the flag directly: a real check-out may or may not change the ETag, the guard must hold
    env.graph.node(env.drive, OLD).checked_out = True
    env.confirm_deletions()
    env.archiver("live").run()
    assert env.graph.exists(env.drive, OLD)  # still in SharePoint, untouched
    assert _catalog(env, OLD)["state"] == "skipped"
    assert "skipped:checked_out" in env.actions()
    assert not _archive_file_exists(env, OLD)
    assert env.graph.exists(env.drive, OLDER) is False  # the other file went through normally


def _archive_file_exists(env: Env, path: str) -> bool:
    rel = _catalog(env, path)["dest_rel_path"]
    return (Path(env.cfg.destination.root) / rel).exists()


def _copy_then_change_rules(env: Env, sql: str, params: tuple = ()) -> None:
    env.archiver("copy").run()  # both files copied and verified; SharePoint untouched
    assert _catalog(env, OLD)["state"] == "stored"
    lib = env.db.one("SELECT id FROM libraries")
    env.db.execute(sql, (lib["id"], *params))
    env.confirm_deletions()
    env.archiver("live").run()


def test_a_folder_pinned_after_the_copy_is_never_deleted(env: Env):
    _copy_then_change_rules(
        env,
        "INSERT INTO rules(library_id,path,kind,created_at) VALUES (?, 'Clients', 'never', 'now')",
    )
    assert env.graph.exists(env.drive, OLD)  # pinned: stays in SharePoint
    assert _catalog(env, OLD)["state"] == "skipped" and _catalog(env, OLD)["error"] == "pinned"
    assert not _archive_file_exists(env, OLD)  # its copy is removed again
    assert not env.graph.exists(env.drive, OLDER)  # the unpinned one went through


def test_a_longer_retention_set_after_the_copy_is_honoured(env: Env):
    _copy_then_change_rules(
        env,
        "INSERT INTO rules(library_id,path,kind,value,created_at) "
        "VALUES (?, 'Clients', 'retention', '10y', 'now')",
    )
    assert env.graph.exists(env.drive, OLD)
    assert _catalog(env, OLD)["error"] == "no_longer_eligible"
    assert not env.graph.exists(env.drive, OLDER)
