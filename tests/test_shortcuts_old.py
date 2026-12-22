"""Shortcuts can be turned off (globally or per site), and the explorer's "older than" view."""

from __future__ import annotations

from sharecellar.config import AppConfig
from sharecellar.engine.restore import restore

from .conftest import Env
from .test_web import _login, web  # noqa: F401 - fixture

DOC = "Clients/contrat 2019.docx"
STUB = DOC + " (archivé).url"


def _run(env: Env, **over):
    a = env.archiver(mode="live", **over)
    env.confirm_deletions()
    a.run()
    return a


def test_no_shortcut_when_turned_off_and_file_still_restorable(env: Env):
    a = _run(env, stub__enabled=False)
    assert not env.graph.exists(env.drive, DOC)
    assert not env.graph.exists(env.drive, STUB)
    row = env.db.one("SELECT * FROM catalog WHERE orig_path=?", (DOC,))
    assert row["state"] == "archived" and row["stub_item_id"] is None
    assert "no_stub" in env.actions() and "stub_created" not in env.actions()
    restore(a.cfg, env.db, env.graph, env.audit, row["id"])
    assert env.graph.exists(env.drive, DOC)
    env.archiver(mode="live").run()  # restored on purpose: not archived again
    assert env.graph.exists(env.drive, DOC)


def test_a_site_can_override_the_general_setting(env: Env):
    data = env.cfg.model_dump()
    data["sites"][0]["shortcuts"] = False
    env.cfg = AppConfig.model_validate(data)
    _run(env)
    assert not env.graph.exists(env.drive, DOC) and not env.graph.exists(env.drive, STUB)

    data["stub"]["enabled"] = False
    data["sites"][0]["shortcuts"] = True
    cfg = AppConfig.model_validate(data)
    assert cfg.shortcuts_for(cfg.sites[0]) is True


def test_explorer_lists_old_files_and_shows_archived_ones_without_shortcut(web):  # noqa: F811
    client, svc, token, env = web
    csrf = _login(client, svc, token)
    lib = svc.db.one("SELECT id FROM libraries")["id"]

    now = client.get(f"/api/old?library_id={lib}").json()
    paths = {i["path"] for i in now["items"]}
    assert paths == {DOC, "Archives/vieux.pdf"}  # 3 years configured, exclusions applied
    assert now["total"] == 2 and now["eligible"] == 2

    # a different age only changes the view: 7 years keeps the 8-year-old file only
    seven = client.get(f"/api/old?library_id={lib}&years=7").json()
    assert [i["path"] for i in seven["items"]] == ["Archives/vieux.pdf"]
    one = client.get(f"/api/old?library_id={lib}&years=1").json()
    assert one["total"] == 2
    tree = client.get(f"/api/tree?library_id={lib}&years=7").json()
    old = {i["name"]: i.get("old_files") for i in tree["items"] if i["folder"]}
    assert old == {"Archives": 1, "Clients": 0}  # same count as the list: exclusions applied

    client.post("/api/rules", headers={"x-csrf-token": csrf},
                json={"library_id": lib, "path": "Archives", "kind": "never"})  # fmt: skip
    assert [i["path"] for i in client.get(f"/api/old?library_id={lib}").json()["items"]] == [DOC]

    env.graph.read_only = False
    svc.cfg.stub.enabled = False
    plan = client.get("/api/plan").json()
    client.post("/api/confirm-deletions", headers={"x-csrf-token": csrf},
                json={"plan_id": plan["plan_id"], "password": "correct horse battery"})  # fmt: skip
    svc.run_now("test")
    sub = client.get(f"/api/tree?library_id={lib}&path=Clients").json()["items"]
    archived = [i for i in sub if i["status"] == "archived"]
    assert [i["name"] for i in archived] == ["contrat 2019.docx"] and archived[0]["catalog_id"]
    assert not any(i["name"].endswith(".url") for i in sub)


def test_shortcut_setting_is_saved_from_the_web(env: Env, tmp_path):
    import yaml
    from fastapi.testclient import TestClient

    from sharecellar.service import Service
    from sharecellar.web.app import create_app
    from sharecellar.web.security import hash_password

    from .conftest import make_config

    data = make_config(env.tmp)
    data["web"] = {"enabled": True}
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    svc = Service(AppConfig.model_validate(data), db=env.db, audit=env.audit,
                  graph_factory=lambda c: env.graph, config_path=path)  # fmt: skip
    env.db.execute("INSERT INTO users(username, pw_hash, role, created_at) VALUES (?,?,?,?)",
                   ("admin", hash_password("correct horse battery"), "admin", "2026-01-01"))  # fmt: skip
    client = TestClient(create_app(svc), client=("192.168.1.50", 40000))
    csrf = client.post("/api/login", json={"username": "admin", "password": "correct horse battery"}).json()["csrf"]  # fmt: skip
    h = {"x-csrf-token": csrf}
    assert client.get("/api/settings").json()["defaults"]["shortcuts"] is True
    assert (
        client.put("/api/settings/general", headers=h, json={"shortcuts": False}).status_code == 200
    )
    assert client.get("/api/settings").json()["defaults"]["shortcuts"] is False
    assert svc.cfg.stub.enabled is False and svc.cfg.stub.suffix == " (archivé).url"
    site = client.get("/api/settings").json()["sites"][0]
    body = {"url": site["url"], "shortcuts": True, "libraries": [{"name": "Documents"}]}
    assert client.put("/api/settings/sites", headers=h, json=body).status_code == 200
    assert svc.cfg.shortcuts_for(svc.cfg.sites[0]) is True
