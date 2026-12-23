"""Archiving limited to some folders (`only`): nothing outside is ever copied or deleted."""

from __future__ import annotations

from sharecellar.config import AppConfig, LibraryConfig
from sharecellar.engine import approval, planner
from sharecellar.service import Service
from tests.conftest import SITE, Env

IN = "Clients/contrat 2019.docx"
OUT = "Archives/vieux.pdf"


def limit(env: Env, *folders: str) -> None:
    data = env.cfg.model_dump()
    data["sites"][0]["libraries"][0]["only"] = list(folders)
    env.cfg = AppConfig.model_validate(data)


def row(env: Env, path: str):
    return env.db.one("SELECT * FROM catalog WHERE orig_path=? ORDER BY id DESC", (path,))


def test_folder_names_are_cleaned_and_compared_like_sharepoint():
    lib = LibraryConfig(name="Documents", only=["\\Clients\\", " Projets / 2019 ", "/", ""])
    assert lib.only == ["Clients", "Projets/2019"]
    assert lib.selects("clients/a.docx") and lib.selects("Projets/2019/x/y.pdf")
    assert not lib.selects("Clients 2/a.docx") and not lib.selects("Projets/2020/a.pdf")
    assert LibraryConfig(name="Documents").selects("anything")


def test_only_the_selected_folders_are_archived(env: Env):
    limit(env, "Clients")
    env.confirm_deletions()
    env.archiver("live").run()
    assert not env.graph.exists(env.drive, IN)
    assert env.graph.exists(env.drive, OUT)
    assert row(env, OUT) is None  # not even copied
    svc = Service(env.cfg, db=env.db, audit=env.audit, graph_factory=lambda _: env.graph)
    plan, _ = svc.plan()
    assert plan.skipped["outside_selection"] == 3  # every old file outside, excluded or not


def test_a_copy_made_before_the_limit_never_leads_to_a_deletion_outside_it(env: Env):
    env.archiver("copy").run()
    assert row(env, OUT)["state"] == "stored"
    limit(env, "Clients")
    env.confirm_deletions()
    env.archiver("live").run()
    assert env.graph.exists(env.drive, OUT)
    assert row(env, OUT)["state"] == "skipped" and row(env, OUT)["error"] == "outside_selection"
    assert not env.graph.exists(env.drive, IN)


def test_a_wider_selection_must_be_authorised_again(env: Env):
    limit(env, "Clients")
    env.confirm_deletions()
    assert approval.is_confirmed(env.cfg, env.db, SITE, "Documents")
    limit(env, "clients/sous-dossier")  # narrower: still covered
    assert approval.is_confirmed(env.cfg, env.db, SITE, "Documents")
    limit(env, "Clients", "Archives")
    assert not approval.is_confirmed(env.cfg, env.db, SITE, "Documents")
    limit(env)  # the whole library
    assert not approval.is_confirmed(env.cfg, env.db, SITE, "Documents")
    env.archiver("live").run()
    assert env.graph.exists(env.drive, IN) and env.graph.exists(env.drive, OUT)  # copies only


def test_an_authorisation_of_the_whole_library_covers_a_selection(env: Env):
    env.confirm_deletions()
    limit(env, "Clients")
    assert approval.is_confirmed(env.cfg, env.db, SITE, "Documents")


def test_archive_now_is_refused_outside_the_selection(env: Env):
    env.archiver("copy").run()  # builds the inventory
    env.db.execute("DELETE FROM catalog")
    limit(env, "Clients")
    item = env.db.one("SELECT item_id FROM items WHERE path=?", (OUT,))["item_id"]
    env.confirm_deletions()
    env.archiver("live").run(force_items=[item])
    assert env.graph.exists(env.drive, OUT) and row(env, OUT) is None
    assert "skipped:outside_selection" in env.actions()


def test_a_folder_added_to_the_selection_is_taken_at_the_next_run(env: Env):
    env.archiver("copy").run()
    limit(env, "Clients")
    env.confirm_deletions()
    env.archiver("live").run()
    limit(env, "Clients", "Archives")
    env.confirm_deletions()
    env.archiver("live").run()
    assert not env.graph.exists(env.drive, OUT)


def test_the_explorer_does_not_call_archivable_what_is_outside(env: Env):
    env.archiver("copy").run()
    env.db.execute("DELETE FROM catalog")
    limit(env, "Clients")
    svc = Service(env.cfg, db=env.db, audit=env.audit, graph_factory=lambda _: env.graph)
    lib = svc.configured_libraries()[0]
    rules = planner.RuleSet.load(env.db, lib.id)
    from sharecellar.util import utcnow

    def status(path: str) -> str:
        r = env.db.one("SELECT * FROM items WHERE path=?", (path,))
        return planner.item_status(env.cfg, env.db, lib, rules, r, utcnow())["status"]

    assert status(IN) == "archivable" and status(OUT) == "active"
