"""Deletions are authorised library by library; archived files stay where they are and restorable."""

from __future__ import annotations

from pathlib import Path

import pytest

from sharecellar.config import AppConfig, ConfigError
from sharecellar.engine import approval
from sharecellar.engine.restore import restore
from sharecellar.service import Service
from tests.conftest import SITE, Env, make_config

OLD = "Clients/contrat 2019.docx"


def row(env: Env, path: str):
    return env.db.one("SELECT * FROM catalog WHERE orig_path=? ORDER BY id DESC", (path,))


def test_a_library_added_after_the_authorisation_is_only_copied(env: Env):
    env.confirm_deletions()
    data = env.cfg.model_dump()
    data["sites"][0]["libraries"].append({"name": "Factures"})
    env.cfg = AppConfig.model_validate(data)
    env.graph.add_site(SITE, "Compta", ["Documents", "Factures"])
    drives = {d["name"]: d["id"] for d in env.graph.list_drives(env.graph.resolve_site(SITE)["id"])}
    from sharecellar.testing.fakegraph import years_ago

    env.graph.add_file(drives["Factures"], "f.pdf", b"f" * 90, modified=years_ago(6))
    env.archiver("live").run()
    assert not env.graph.exists(drives["Documents"], OLD)  # authorised
    assert env.graph.exists(drives["Factures"], "f.pdf")  # not authorised yet: copy only
    assert row(env, "f.pdf")["state"] == "stored"


def test_a_shorter_retention_must_be_authorised_again(env: Env):
    env.confirm_deletions()
    assert approval.is_confirmed(env.cfg, env.db, SITE, "Documents")
    data = env.cfg.model_dump()
    data["defaults"]["retention"] = "10y"
    assert approval.is_confirmed(AppConfig.model_validate(data), env.db, SITE, "Documents")
    data["defaults"]["retention"] = "1y"
    assert not approval.is_confirmed(AppConfig.model_validate(data), env.db, SITE, "Documents")


def test_a_shortcut_that_keeps_failing_leaves_the_file_restorable(env: Env, monkeypatch):
    env.confirm_deletions()
    real = env.graph.upload

    def broken(*a, **k):
        raise OSError("boom")

    monkeypatch.setattr(env.graph, "upload", broken)
    for _ in range(7):
        env.archiver("live").run()
    assert row(env, OLD)["state"] == "deleted"
    monkeypatch.setattr(env.graph, "upload", real)
    restore(env.cfg, env.db, env.graph, env.audit, row(env, OLD)["id"])
    assert env.graph.exists(env.drive, OLD)


def test_a_copy_restored_under_another_name_is_not_archived_again(env: Env):
    env.confirm_deletions()
    env.archiver("live").run()
    cid = row(env, OLD)["id"]
    parent = next(i["id"] for i in [env.graph.child_by_name(env.drive, "root", "Clients")] if i)
    env.graph.upload(env.drive, parent, "contrat 2019.docx", b"someone else's file")
    res = restore(env.cfg, env.db, env.graph, env.audit, cid, rename_on_conflict=True)
    assert res["name"] != "contrat 2019.docx"
    env.archiver("live").run()
    assert env.graph.exists(env.drive, "Clients/" + res["name"])


def test_settings_cannot_move_a_folder_that_holds_archives(tmp_path: Path, env: Env):
    import yaml

    raw = make_config(env.tmp)
    (env.tmp / "config.yaml").write_text(yaml.safe_dump(raw), encoding="utf-8")
    env.archiver("copy").run()
    svc = Service(env.cfg, db=env.db, audit=env.audit, graph_factory=lambda _: env.graph,
                  config_path=env.tmp / "config.yaml")  # fmt: skip
    site = env.cfg.sites[0].model_dump(exclude_none=True, mode="json")
    with pytest.raises(ConfigError, match="ne peut plus être changé"):
        svc.update_settings({"sites": [{**site, "folder": "Ailleurs"}]}, "alice")
    other = {"url": SITE.replace("Compta", "RH"), "libraries": [{"name": "Documents"}]}
    svc.update_settings({"sites": [site, other]}, "alice")  # adding is always possible
