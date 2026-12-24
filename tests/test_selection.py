"""What gets archived is chosen folder by folder: nothing left out is ever copied or deleted."""

from __future__ import annotations

import json

import pytest

from sharecellar.config import AppConfig, LibraryConfig
from sharecellar.db import Database
from sharecellar.engine import approval, planner
from sharecellar.engine.inventory import ensure_libraries, sync_library
from sharecellar.service import Service
from sharecellar.util import utcnow
from tests.conftest import SITE, Env

IN = "Clients/contrat 2019.docx"
OUT = "Archives/vieux.pdf"


def configure(env: Env, **library) -> None:
    data = env.cfg.model_dump()
    data["sites"][0]["libraries"][0].update(library)
    env.cfg = AppConfig.model_validate(data)


def lib_id(env: Env) -> int:
    return env.db.one("SELECT id FROM libraries")["id"]


def choose(env: Env, path: str, archive: bool) -> None:
    item = env.db.one("SELECT item_id FROM items WHERE path=?", (path,))
    env.db.execute(
        "INSERT OR REPLACE INTO rules(library_id,path,kind,created_at,item_id) VALUES (?,?,?,'now',?)",
        (lib_id(env), path, "always" if archive else "never", item and item["item_id"]),
    )  # fmt: skip


def row(env: Env, path: str):
    return env.db.one("SELECT * FROM catalog WHERE orig_path=? ORDER BY id DESC", (path,))


def confirmed(env: Env) -> bool:
    return approval.is_confirmed(env.cfg, env.db, SITE, "Documents")


def inventory(env: Env) -> None:
    env.archiver("copy").run()
    env.db.execute("DELETE FROM catalog")


def test_folder_names_are_cleaned_and_compared_like_sharepoint():
    lib = LibraryConfig(name="Documents", only=["\\Clients\\", " Projets / 2019 ", "/", ""])
    assert lib.only == ["Clients", "Projets/2019"]
    rules = planner.RuleSet(base=False, always={f.casefold(): f for f in lib.only})
    assert rules.selected("clients/a.docx") and rules.selected("Projets/2019/x/y.pdf")
    assert not rules.selected("Clients 2/a.docx") and not rules.selected("Projets/2020/a.pdf")


def test_the_nearest_choice_wins():
    rules = planner.RuleSet(base=False, always={"a": "A", "a/b/c": "A/B/C"}, never={"a/b": "A/B"})
    assert [rules.selected(p) for p in ("x", "A/f", "A/B/f", "A/B/C/f")] == [
        False,
        True,
        False,
        True,
    ]
    assert rules.pinned_by("a/b/f") == "a/b" and rules.pinned_by("x") is None


def test_only_the_listed_folders_are_archived(env: Env):
    configure(env, only=["Clients"])
    env.confirm_deletions()
    env.archiver("live").run()
    assert not env.graph.exists(env.drive, IN)
    assert env.graph.exists(env.drive, OUT)
    assert row(env, OUT) is None  # not even copied


def test_a_library_waiting_for_a_choice_archives_nothing(env: Env):
    configure(env, opt_in=True)
    env.confirm_deletions()
    env.archiver("live").run()
    assert env.graph.exists(env.drive, IN) and env.graph.exists(env.drive, OUT)
    assert env.db.one("SELECT count(*) c FROM catalog")["c"] == 0
    choose(env, "Clients", True)
    env.confirm_deletions()
    env.archiver("live").run()
    assert not env.graph.exists(env.drive, IN) and env.graph.exists(env.drive, OUT)


def test_leaving_a_folder_out_after_its_copy_never_deletes_it(env: Env):
    env.archiver("copy").run()
    assert row(env, OUT)["state"] == "stored"
    choose(env, "Archives", False)
    env.confirm_deletions()
    env.archiver("live").run()
    assert env.graph.exists(env.drive, OUT)
    assert row(env, OUT)["state"] == "skipped" and row(env, OUT)["error"] == "pinned"
    assert not env.graph.exists(env.drive, IN)


def test_what_is_chosen_again_is_taken_at_the_next_run(env: Env):
    env.archiver("copy").run()
    choose(env, "Archives", False)
    env.confirm_deletions()
    env.archiver("live").run()
    env.db.execute("DELETE FROM rules")
    env.confirm_deletions()
    env.archiver("live").run()
    assert not env.graph.exists(env.drive, OUT)


def test_anything_chosen_after_the_authorisation_must_be_read_again(env: Env):
    inventory(env)
    configure(env, opt_in=True)
    choose(env, "Clients", True)
    env.confirm_deletions()
    assert confirmed(env)
    choose(env, IN, False)  # leaving things out stays covered
    assert confirmed(env)
    choose(env, "Archives", True)
    assert not confirmed(env)
    env.archiver("live").run()
    assert env.graph.exists(env.drive, IN) and env.graph.exists(env.drive, OUT)  # copies only


def test_an_exclusion_lifted_must_be_read_again(env: Env):
    inventory(env)
    choose(env, "Archives", False)
    env.confirm_deletions()
    assert confirmed(env)
    env.db.execute("DELETE FROM rules")
    assert not confirmed(env)


def test_an_authorisation_of_the_whole_library_covers_a_choice(env: Env):
    env.confirm_deletions()
    configure(env, only=["Clients"])
    assert confirmed(env)


def test_a_0_7_0_authorisation_is_still_understood(env: Env):
    configure(env, only=["Clients"])
    env.db.set_meta("deletions_confirmed", "1")
    old = {approval.library_key(SITE, "Documents"): {"retention": "3y", "only": ["Clients"]}}
    env.db.set_meta(approval.META_KEY, json.dumps(old))
    assert confirmed(env)
    configure(env, only=[])
    assert not confirmed(env)


@pytest.mark.parametrize("archive", [False, True])
def test_a_renamed_folder_keeps_its_choice(env: Env, archive: bool):
    inventory(env)
    configure(env, opt_in=archive)
    choose(env, "Archives", archive)
    env.confirm_deletions()
    node = env.graph.node(env.drive, "Archives")
    node.name = "Anciens dossiers"
    env.graph._touch(env.drive, node)
    env.archiver("live").run()
    assert env.db.one("SELECT path FROM rules")["path"] == "Anciens dossiers"
    assert env.graph.exists(env.drive, "Anciens dossiers/vieux.pdf") is not archive
    assert confirmed(env)  # renaming is not choosing something new


def test_a_full_inventory_does_not_lose_a_fresh_choice(env: Env):
    inventory(env)
    env.db.execute(
        "INSERT INTO rules(library_id,path,kind,created_at) VALUES (?,'Archives','never','now')",
        (lib_id(env),),
    )
    node = env.graph.node(env.drive, "Archives")
    node.name = "Anciens dossiers"
    env.graph._touch(env.drive, node)
    archiver = env.archiver("copy")
    lib = ensure_libraries(env.cfg, env.db, archiver.graph)[0]
    sync_library(env.cfg, env.db, archiver.graph, lib, full=True)
    assert env.db.one("SELECT path FROM rules")["path"] == "Anciens dossiers"


def test_archive_now_is_refused_on_what_is_not_chosen(env: Env):
    inventory(env)
    configure(env, only=["Clients"])
    item = env.db.one("SELECT item_id FROM items WHERE path=?", (OUT,))["item_id"]
    env.confirm_deletions()
    env.archiver("live").run(force_items=[item])
    assert env.graph.exists(env.drive, OUT) and row(env, OUT) is None
    assert "skipped:outside_selection" in env.actions()


def test_the_explorer_does_not_call_archivable_what_is_left_out(env: Env):
    inventory(env)
    configure(env, only=["Clients"])
    svc = Service(env.cfg, db=env.db, audit=env.audit, graph_factory=lambda _: env.graph)
    lib = svc.configured_libraries()[0]
    rules = planner.RuleSet.load(env.db, lib.id, lib.lib_cfg)

    def status(path: str) -> str:
        r = env.db.one("SELECT * FROM items WHERE path=?", (path,))
        return planner.item_status(env.cfg, env.db, lib, rules, r, utcnow())["status"]

    assert status(IN) == "archivable" and status(OUT) == "off"


def test_an_older_database_gets_the_new_rules_table(tmp_path):
    db = Database(tmp_path / "state.db")
    db.execute("INSERT INTO libraries(site_url,name) VALUES ('u','Documents')")
    with db.tx() as c:  # the table as 0.7.0 created it
        c.execute("DROP TABLE rules")
        c.execute(
            "CREATE TABLE rules (id INTEGER PRIMARY KEY AUTOINCREMENT, library_id INTEGER NOT NULL "
            "REFERENCES libraries(id), path TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN "
            "('never', 'retention')), value TEXT, note TEXT, created_by TEXT, created_at TEXT NOT NULL, "
            "UNIQUE (library_id, path, kind))"
        )
        c.execute("INSERT INTO rules(library_id,path,kind,created_at) VALUES (1,'RH','never','x')")
    db.close()
    again = Database(tmp_path / "state.db")
    again.execute(
        "INSERT INTO rules(library_id,path,kind,created_at) VALUES (1,'Projets','always','x')"
    )
    assert [r["path"] for r in again.query("SELECT path FROM rules ORDER BY id")] == [
        "RH",
        "Projets",
    ]
    before = again.get_meta("gen")
    again.execute("DELETE FROM rules WHERE path='RH'")
    assert again.get_meta("gen") != before  # the views still notice a change of choice
