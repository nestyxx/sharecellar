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
    token = re.search(r"setup token: (\S+)", capsys.readouterr().out).group(1)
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


def test_folder_selection_is_saved_shown_and_checked(ui):
    client, svc, _ = ui
    body = {
        "url": SITE,
        "enabled": True,
        "libraries": [{"name": "Documents", "only": ["clients", "Nulle part"]}],
    }
    pv = client.post("/api/settings/preview", json=body).json()
    assert pv["ok"] and pv["missing"] == ["Nulle part"]
    assert client.put("/api/settings/sites", json=body).status_code == 200
    assert client.get("/api/settings").json()["sites"][0]["libraries"][0]["only"] == [
        "clients",
        "Nulle part",
    ]
    assert client.get("/api/overview").json()["libraries"][0]["only"] == ["clients", "Nulle part"]
    assert client.get("/api/plan").json()["only"] == [
        {"library": "Documents", "folders": ["clients", "Nulle part"]}
    ]
