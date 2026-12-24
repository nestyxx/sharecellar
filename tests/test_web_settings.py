"""Settings and logs endpoints of the web UI (multi-site configuration without editing YAML)."""

from __future__ import annotations

import re

import pytest
import yaml
from fastapi.testclient import TestClient

from sharecellar.config import AppConfig
from sharecellar.service import Service
from sharecellar.web.app import create_app

from .conftest import SITE, Env, make_config

PW = "correct horse battery"
SITE2 = "https://contoso.sharepoint.example/sites/Direction"


@pytest.fixture
def ui(env: Env, capsys):
    data = make_config(env.tmp, mode="copy")
    data["web"] = {"enabled": True}
    cfg_path = env.tmp / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(data), encoding="utf-8")
    env.graph.add_site(SITE2, "Direction", ["Documents", "Contrats"])
    cfg = AppConfig.model_validate(data)
    svc = Service(
        cfg, db=env.db, audit=env.audit, graph_factory=lambda c: env.graph, config_path=cfg_path
    )
    svc.sync_only()
    app = create_app(svc)
    token = re.search(r"configuration : (\S+)", capsys.readouterr().out).group(1)
    client = TestClient(app, client=("192.168.1.50", 40000))
    r = client.post("/api/setup", json={"token": token, "username": "admin", "password": PW})
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = client.get("/api/session").json()["csrf"]
    return client, svc, env


def test_settings_snapshot(ui):
    client, svc, _ = ui
    s = client.get("/api/settings").json()
    assert s["editable"] and s["source"] == "file" and s["mode"] == "copy"
    assert s["sites"][0]["url"] == SITE and s["sites"][0]["libraries"][0]["name"] == "Documents"
    assert s["logs_dir"] == str(svc.audit.dir) and s["safety"]["allow_deletions"] is True


def test_discover_add_preview_edit_remove(ui):
    client, svc, env = ui
    found = client.post("/api/settings/discover", json={"url": SITE2}).json()
    assert [lib["name"] for lib in found["libraries"]] == ["Documents", "Contrats"]
    # a site that does not exist -> friendly message, not a stack trace
    bad = client.post("/api/settings/discover", json={"url": SITE2 + "Nope"})
    assert bad.status_code == 400 and "Sites.Selected" in bad.json()["detail"]
    assert (
        client.post("/api/settings/discover", json={"url": "http://evil.test/x"}).status_code == 422
    )

    body = {
        "url": SITE2,
        "label": "Direction générale",
        "enabled": True,
        "folder": None,
        "retention": "7y",
        "libraries": [
            {"name": "Documents", "folder": None},
            {"name": "Contrats", "retention": "10y"},
        ],
    }
    pv = client.post("/api/settings/preview", json=body).json()
    assert pv["ok"]
    # each site has its own folder, named after its address; other libraries get a sub-folder
    assert [p["path"] for p in pv["paths"]] == [
        "/" + SITE2.rsplit("/", 1)[-1],
        "/" + SITE2.rsplit("/", 1)[-1] + "/Contrats",
    ]

    assert client.post("/api/settings/sites", json=body).status_code == 200
    assert client.post("/api/settings/sites", json=body).status_code == 409  # already there
    s = client.get("/api/settings").json()
    assert s["source"] == "web" and [x["url"] for x in s["sites"]] == [SITE, SITE2]
    assert (env.tmp / "data" / "settings.yaml").exists()
    assert len(svc.cfg.sites) == 2  # applied live, no restart
    assert svc.audit.multi_site

    # collision: the first site forced into the folder of the second one
    first = {"url": SITE, "folder": SITE2.rsplit("/", 1)[-1], "libraries": [{"name": "Documents"}]}
    r = client.post("/api/settings/preview", json=first).json()
    assert r["ok"] is False and "même dossier du NAS" in r["error"]

    upd = dict(body, enabled=False)
    assert client.put("/api/settings/sites", json=upd).status_code == 200
    assert client.get("/api/settings").json()["sites"][1]["enabled"] is False
    assert client.delete("/api/settings/sites", params={"url": SITE2}).status_code == 200
    assert len(svc.cfg.sites) == 1


def test_cannot_remove_a_site_that_has_archived_files(ui):
    client, svc, env = ui
    svc.run_now(trigger="test")
    lib = client.get("/api/settings").json()["sites"][0]["libraries"][0]
    assert lib["tracked"] > 0
    r = client.delete("/api/settings/sites", params={"url": SITE})
    assert r.status_code == 409 and "en pause" in r.json()["detail"]


def test_general_settings_validated_and_applied(ui):
    client, svc, _ = ui
    ok = {"retention": "10y", "schedule": "0 4 * * 1", "unc_prefix": r"\\SRV\archives",
          "nas_mode": "auto", "settle_minutes": 20, "scan_minutes": 10}  # fmt: skip
    assert client.put("/api/settings/general", json=ok).status_code == 200
    assert svc.cfg.defaults.schedule == "0 4 * * 1" and str(svc.cfg.defaults.retention) == "10y"
    assert svc.cfg.nas_edits.mode == "auto" and svc.cfg.destination.unc_prefix == r"\\SRV\archives"
    for bad in ({"retention": "soon"}, {"schedule": "every day"}, {"nas_mode": "yolo"}):
        assert client.put("/api/settings/general", json={**ok, **bad}).status_code in (400, 422)
    # the safety mode stays in config.yaml: it cannot be changed from the web
    assert svc.cfg.defaults.mode == "copy"


def test_logs_endpoints(ui):
    client, svc, env = ui
    files = client.get("/api/logs").json()
    names = [f["name"] for f in files["files"]]
    assert "journal.log" in names and "journal.jsonl" in names
    txt = client.get("/api/logs/file", params={"name": "journal.log", "view": "true"})
    assert txt.status_code == 200 and "ShareCellar" in txt.text
    for evil in ("../../etc/passwd", "..\\x.log", "runs/../../x.log", "/etc/passwd", "a.txt"):
        assert client.get("/api/logs/file", params={"name": evil}).status_code in (400, 404, 422)


def test_a_site_saved_from_the_web_keeps_what_the_explorer_relies_on(ui):
    client, svc, _ = ui
    body = {"url": SITE, "enabled": True, "libraries": [{"name": "Documents", "opt_in": True}]}
    assert client.put("/api/settings/sites", json=body).status_code == 200
    assert client.get("/api/settings").json()["sites"][0]["libraries"][0]["opt_in"] is True
    assert client.get("/api/overview").json()["libraries"][0]["choice"] == {
        "all": False,
        "on": [],
        "off": [],
    }
    assert client.get("/api/plan").json()["count"] == 0


def mode_body(**over):
    return {"mode": "live", "deletion_method": "recycle_bin", "max_deletions_per_run": 5} | over


def test_going_live_from_the_web_asks_for_the_password_and_a_new_review(ui):
    client, svc, env = ui
    put = lambda body: client.put("/api/settings/mode", json=body)  # noqa: E731
    assert put(mode_body()).status_code == 403
    assert put(mode_body(password="wrong password")).status_code == 403
    assert put(mode_body(password=PW, max_deletions_per_run=0)).status_code == 422
    assert svc.cfg.effective_mode == "copy"
    env.db.set_meta("deletions_confirmed", "1")  # an authorisation left over from before
    assert put(mode_body(password=PW)).status_code == 200
    assert svc.cfg.effective_mode == "live" and svc.cfg.deletions_allowed
    assert svc.cfg.defaults.max_deletions_per_run == 5
    assert env.db.get_meta("deletions_confirmed") == "0"  # the plan has to be read again
    assert any(r["action"] == "event:mode_changed" for r in svc.audit.tail(10))
    # back to a harmless mode: no password needed, and deletions are no longer allowed
    assert put(mode_body(mode="dry-run")).status_code == 200
    assert svc.cfg.effective_mode == "dry-run" and not svc.cfg.safety.allow_deletions


def test_a_dry_run_forced_by_the_container_cannot_be_lifted_from_the_web(ui, monkeypatch):
    client, svc, _ = ui
    monkeypatch.setenv("SHARECELLAR_FORCE_DRY_RUN", "1")
    assert client.get("/api/settings").json()["forced_dry_run"] is True
    r = client.put("/api/settings/mode", json=mode_body(password=PW))
    assert r.status_code == 409 and "SHARECELLAR_FORCE_DRY_RUN" in r.json()["detail"]
    assert svc.cfg.effective_mode == "dry-run" and svc.settings_source() == "file"


def test_a_restore_outside_live_mode_is_refused_at_once(ui):
    client, _, _ = ui
    r = client.post("/api/restore-folder", json={"library_id": 1, "path": "x", "confirm": True})
    assert r.status_code == 409 and "Réel" in r.json()["detail"]


def test_adding_a_site_reads_its_inventory_without_being_asked(ui, monkeypatch):
    client, svc, _ = ui
    started = []
    monkeypatch.setattr(svc, "sync_in_background", lambda: started.append(True))
    body = {"url": SITE2, "label": "D", "enabled": True, "libraries": [{"name": "Documents"}]}
    assert client.post("/api/settings/sites", json=body).json() == {"ok": True, "syncing": True}
    # a change that adds nothing does not crawl SharePoint again
    body["label"] = "Direction"
    assert client.put("/api/settings/sites", json=body).json() == {"ok": True, "syncing": False}
    assert started == [True]
