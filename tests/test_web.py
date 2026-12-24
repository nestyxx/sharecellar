from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from sharecellar.config import AppConfig
from sharecellar.service import Service
from sharecellar.web.app import create_app
from sharecellar.web.security import hash_password, network_allowed, verify_password

from .conftest import Env, make_config

PW = "correct horse battery"


@pytest.fixture
def web(env: Env, capsys):
    data = make_config(env.tmp, mode="live")
    data["web"] = {"enabled": True}
    cfg = AppConfig.model_validate(data)
    svc = Service(cfg, db=env.db, audit=env.audit, graph_factory=lambda c: env.graph)
    svc.sync_only()
    app = create_app(svc)
    token = re.search(r"configuration : (\S+)", capsys.readouterr().out).group(1)
    client = TestClient(app, client=("192.168.1.50", 40000))
    return client, svc, token, env


def _login(client, svc, token):
    r = client.post("/api/setup", json={"token": token, "username": "admin", "password": PW})
    assert r.status_code == 200, r.text
    return client.get("/api/session").json()["csrf"]


def test_password_hashing():
    h = hash_password(PW)
    assert verify_password(PW, h) and not verify_password("nope", h)
    with pytest.raises(ValueError):
        hash_password("short")


def test_lan_only():
    nets = ["10.0.0.0/8", "192.168.0.0/16", "127.0.0.0/8"]
    assert network_allowed("192.168.1.9", nets) and network_allowed("127.0.0.1", nets)
    assert not network_allowed("8.8.8.8", nets) and not network_allowed(None, nets)


def test_public_ip_is_rejected(web):
    _, svc, _, _ = web
    outsider = TestClient(create_app(svc), client=("203.0.113.9", 1))
    assert outsider.get("/").status_code == 403
    assert outsider.get("/api/session").status_code == 403


def test_no_default_account_and_setup_needs_token(web):
    client, _, token, _ = web
    assert client.get("/api/session").json()["setup_required"] is True
    assert (
        client.post("/api/login", json={"username": "admin", "password": "admin"}).status_code
        == 401
    )
    bad = client.post("/api/setup", json={"token": "wrong", "username": "a", "password": PW})
    assert bad.status_code == 403
    weak = client.post("/api/setup", json={"token": token, "username": "a", "password": "short"})
    assert weak.status_code == 422
    assert client.get("/api/overview").status_code == 401  # nothing is open before login


def test_login_throttle_and_csrf(web):
    client, svc, token, _ = web
    csrf = _login(client, svc, token)
    # mutating call without the CSRF header is refused even with a valid cookie
    assert client.post("/api/sync").status_code == 403
    assert client.post("/api/sync", headers={"x-csrf-token": csrf}).status_code == 200
    other = TestClient(create_app(svc), client=("192.168.1.77", 1))
    for _ in range(5):
        assert (
            other.post("/api/login", json={"username": "admin", "password": "bad"}).status_code
            == 401
        )
    assert other.post("/api/login", json={"username": "admin", "password": PW}).status_code == 429


def test_folders_are_chosen_in_the_explorer(web):
    client, svc, token, env = web
    h = {"x-csrf-token": _login(client, svc, token)}
    lib = svc.db.one("SELECT id FROM libraries")["id"]

    def choose(path: str, archive: bool) -> dict:
        r = client.post(
            "/api/selection", headers=h, json={"library_id": lib, "path": path, "archive": archive}
        )
        assert r.status_code == 200, r.text
        return r.json()

    def tree(path: str = "") -> dict:
        return client.get("/api/tree", params={"library_id": lib, "path": path}).json()

    def entry(name: str, path: str = "") -> dict:
        return next(i for i in tree(path)["items"] if i["name"] == name)

    assert tree()["selected"] and tree()["to_archive"]["files"] == 2
    choose("", False)  # nothing at all, then two places only
    assert not tree()["selected"] and tree()["to_archive"]["files"] == 0
    choose("Archives", True)
    assert entry("Archives")["selected"] and not entry("Clients")["selected"]
    assert tree()["mixed"] == 1 and tree()["to_archive"]["files"] == 1
    choose("Archives/vieux.pdf", False)
    assert entry("Archives")["mixed"] == 1 and entry("vieux.pdf", "Archives")["status"] == "off"
    choose("Archives", True)  # an answer on a folder replaces what was chosen inside
    assert entry("Archives")["mixed"] == 0 and entry("vieux.pdf", "Archives")["selected"]
    assert client.get("/api/overview").json()["libraries"][0]["choice"] == {
        "all": False,
        "on": ["Archives"],
        "off": [],
    }
    choose("", True)
    assert tree()["mixed"] == 0 and svc.db.one("SELECT count(*) c FROM rules")["c"] == 0
    assert (
        client.post(
            "/api/selection", json={"library_id": lib, "path": "", "archive": False}
        ).status_code
        == 403
    )
    bad = client.post(
        "/api/selection", headers=h, json={"library_id": lib, "path": "Nulle part", "archive": True}
    )
    assert bad.status_code == 404


def test_a_choice_made_after_the_authorisation_asks_for_a_new_review(web):
    client, svc, token, env = web
    h = {"x-csrf-token": _login(client, svc, token)}
    lib = svc.db.one("SELECT id FROM libraries")["id"]

    def choose(path: str, archive: bool) -> bool:
        body = {"library_id": lib, "path": path, "archive": archive}
        return client.post("/api/selection", headers=h, json=body).json()["needs_review"]

    choose("Archives", False)
    pid = client.get("/api/plan").json()["plan_id"]
    svc.confirm_deletions(pid, "admin")
    assert choose("Clients", False) is False  # less than what was read
    assert choose("Archives", True) is True
    assert client.get("/api/plan").json()["confirmed"] is False


def test_tree_pin_inheritance_and_status(web):
    client, svc, token, env = web
    csrf = _login(client, svc, token)
    h = {"x-csrf-token": csrf}
    lib = svc.db.one("SELECT id FROM libraries")["id"]
    root = client.get(f"/api/tree?library_id={lib}").json()
    names = {i["name"]: i for i in root["items"]}
    assert names["Archives"]["folder"] and names["Archives"]["old_files"] >= 1
    assert names["notes.one"]["status"] == "archivable"  # glob exclusion applies at run time
    r = client.post(
        "/api/rules", headers=h, json={"library_id": lib, "path": "Archives", "kind": "never"}
    )
    assert r.status_code == 200
    sub = {
        i["name"]: i
        for i in client.get(f"/api/tree?library_id={lib}&path=Archives").json()["items"]
    }
    assert sub["vieux.pdf"]["status"] == "off" and sub["vieux.pdf"]["pinned_by"] == "Archives"
    rules = client.get("/api/rules").json()
    assert len(rules) == 1
    exported = client.get("/api/rules/export").text
    assert "Archives" in exported and "never" in exported
    client.delete(f"/api/rules/{rules[0]['id']}", headers=h)
    assert client.get("/api/rules").json() == []


def test_invalid_retention_rule_rejected(web):
    client, svc, token, _ = web
    csrf = _login(client, svc, token)
    lib = svc.db.one("SELECT id FROM libraries")["id"]
    r = client.post("/api/rules", headers={"x-csrf-token": csrf},
                    json={"library_id": lib, "path": "Clients", "kind": "retention", "value": "forever"})  # fmt: skip
    assert r.status_code == 422


def test_confirm_deletions_needs_password_and_plan(web):
    client, svc, token, _ = web
    csrf = _login(client, svc, token)
    h = {"x-csrf-token": csrf}
    plan = client.get("/api/plan").json()
    assert plan["count"] == 2 and plan["confirmed"] is False
    wrong = client.post("/api/confirm-deletions", headers=h, json={"plan_id": plan["plan_id"], "password": "nope"})  # fmt: skip
    assert wrong.status_code == 403
    assert not svc.deletions_confirmed
    ok = client.post("/api/confirm-deletions", headers=h, json={"plan_id": plan["plan_id"], "password": PW})  # fmt: skip
    assert ok.status_code == 200 and svc.deletions_confirmed
    assert client.post("/api/revoke-deletions", headers=h).status_code == 200 and not svc.deletions_confirmed  # fmt: skip


def test_archive_now_job_and_restore_via_api(web):
    client, svc, token, env = web
    csrf = _login(client, svc, token)
    h = {"x-csrf-token": csrf}
    lib = svc.db.one("SELECT id FROM libraries")["id"]
    plan = client.get("/api/plan").json()
    client.post(
        "/api/confirm-deletions", headers=h, json={"plan_id": plan["plan_id"], "password": PW}
    )
    iid = env.graph.node(env.drive, "Clients/contrat 2019.docx").id
    r = client.post("/api/items/archive", headers=h, json={"library_id": lib, "item_ids": [iid]})
    assert r.status_code == 200
    svc.process_jobs()
    assert not env.graph.exists(env.drive, "Clients/contrat 2019.docx")
    cat = client.get("/api/catalog?state=archived").json()
    assert cat["total"] >= 1
    cid = next(i["id"] for i in cat["items"] if i["orig_path"] == "Clients/contrat 2019.docx")
    assert client.post(f"/api/catalog/{cid}/restore", headers=h).status_code == 200
    svc.process_jobs()
    assert env.graph.exists(env.drive, "Clients/contrat 2019.docx")
    jobs = client.get("/api/jobs").json()
    assert all(j["state"] == "done" for j in jobs)
    assert client.get("/api/journal/verify").json()["ok"]


def test_static_assets_and_security_headers(web):
    client, *_ = web
    r = client.get("/")
    assert r.status_code == 200 and "script-src 'self'" in r.headers["content-security-policy"]
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/..%2f..%2fconfig.py").status_code == 404
    assert client.get("/healthz").json()["status"] == "ok"


def test_journal_records_events(tmp_path):
    """Logins, rules and emergency stop must all leave a line in the permanent journal."""
    from sharecellar.auditlog import AuditLog

    log = AuditLog(tmp_path / "journal")
    log.event("rule_set", "pinned /Compta", actor="alice")
    log.event("login_failed", "user='bob' from 10.0.0.9")
    rows = log.tail(10)
    assert [r["action"] for r in rows] == ["event:login_failed", "event:rule_set"]
    assert rows[1]["detail"] == "[alice] pinned /Compta"
    assert "Règle enregistrée" in (tmp_path / "journal" / "journal.log").read_text(encoding="utf-8")
    assert log.verify()[0]


def test_static_fonts_served_but_not_traversal(web):
    client, _svc, _token, _env = web
    assert client.get("/static/fonts/inter-latin.woff2").status_code == 200
    assert client.get("/static/style.css").status_code == 200
    assert client.get("/static/../app.py").status_code == 404
    assert client.get("/static/fonts/LICENSES.md").status_code == 404  # only known asset types


def test_journal_download_requires_login_and_returns_the_log(web):
    client, svc, token, _env = web
    assert client.get("/api/journal/download").status_code == 401
    _login(client, svc, token)
    svc.audit.event("run_started", "test", run_id=1)
    r = client.get("/api/journal/download?format=log")
    assert r.status_code == 200 and "#1" in r.text and "2026" in r.text
    assert client.get("/api/journal/download?format=jsonl").text.strip().startswith("{")
    assert client.get("/api/journal/download?format=exe").status_code == 422


def _archive_both_and_login(web):
    client, svc, token, env = web
    csrf = _login(client, svc, token)
    h = {"x-csrf-token": csrf}
    plan = client.get("/api/plan").json()
    client.post(
        "/api/confirm-deletions", headers=h, json={"plan_id": plan["plan_id"], "password": PW}
    )
    svc.run_now("test")
    assert client.get("/api/catalog?state=archived").json()["total"] == 2
    return client, svc, env, h


def test_nas_edit_flag_push_and_overview_via_api(web):
    from pathlib import Path

    client, svc, env, h = _archive_both_and_login(web)
    items = client.get("/api/catalog?state=archived").json()["items"]
    cid = next(i["id"] for i in items if i["orig_path"] == "Clients/contrat 2019.docx")
    assert client.post(f"/api/catalog/{cid}/push-nas", headers=h).status_code == 409  # not edited

    f = Path(env.cfg.destination.root) / next(i["dest_rel_path"] for i in items if i["id"] == cid)
    f.write_bytes(b"edited by a colleague on the NAS")
    assert svc.check_nas_edits()["modified"] == 1
    ov = client.get("/api/overview").json()["nas_edits"]
    assert ov["modified"] == 1 and ov["mode"] == "manual"
    flagged = client.get("/api/catalog?state=archived").json()["items"]
    assert [i["nas_state"] for i in flagged if i["id"] == cid] == ["modified"]

    assert client.post(f"/api/catalog/{cid}/push-nas", headers=h).status_code == 200
    svc.process_jobs()
    assert env.graph.node(env.drive, "Clients/contrat 2019.docx").content == (
        b"edited by a colleague on the NAS"
    )
    assert client.get("/api/overview").json()["nas_edits"]["modified"] == 0


def test_restore_whole_folder_previews_then_queues(web):
    client, svc, env, h = _archive_both_and_login(web)
    lib = svc.db.one("SELECT id FROM libraries")["id"]
    pre = client.post("/api/restore-folder", headers=h, json={"library_id": lib, "path": "Clients"})
    assert pre.json() == {"files": 1, "bytes": pre.json()["bytes"], "edited_on_nas": 0, "queued": 0}
    assert pre.json()["bytes"] > 0
    assert not env.graph.exists(env.drive, "Clients/contrat 2019.docx")  # a preview changes nothing

    # a folder name that is only a prefix of another one must not match ("Client" vs "Clients")
    assert client.post("/api/restore-folder", headers=h,
                       json={"library_id": lib, "path": "Client"}).json()["files"] == 0  # fmt: skip

    done = client.post(
        "/api/restore-folder",
        headers=h,
        json={"library_id": lib, "path": "Clients", "confirm": True},
    )
    assert done.json()["queued"] == 1
    svc.process_jobs()
    assert env.graph.exists(env.drive, "Clients/contrat 2019.docx")
    assert env.graph.exists(env.drive, "Archives/vieux.pdf") is False  # other folder untouched
    assert client.post("/api/restore-folder", headers={}, json={}).status_code in (401, 403, 422)
