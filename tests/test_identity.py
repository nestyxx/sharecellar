"""The connection assistant: storage, start-up without a connection, what the web may change."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from sharecellar import identity
from sharecellar.cli import main
from sharecellar.config import ConfigError, load_config
from sharecellar.graph.api import GraphUnauthorized
from sharecellar.graph.auth import TokenProvider
from sharecellar.service import Service
from sharecellar.web.app import create_app

from .conftest import Env, make_config

PW = "correct horse battery"
TENANT = "11111111-1111-1111-1111-111111111111"
CLIENT = "22222222-2222-2222-2222-222222222222"


def fake_token(cfg) -> str:
    claims = {"tid": cfg.tenant_id, "appid": cfg.client_id, "roles": ["Sites.Selected"]}
    return "h." + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=") + ".s"


def bare_config(tmp: Path, **defaults) -> dict:
    """A config.yaml that says nothing about the connection."""
    data = make_config(tmp, **defaults)
    for key in identity.KEYS:
        del data[key]
    data["web"] = {"enabled": True}
    return data


def write_config(tmp: Path, data: dict) -> Path:
    path = tmp / "config.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def build_ui(env: Env, capsys, data: dict, token=fake_token):
    path = write_config(env.tmp, data)
    svc = Service(load_config(path), db=env.db, audit=env.audit,
                  graph_factory=lambda c: env.graph, token_factory=token, config_path=path)  # fmt: skip
    client = TestClient(create_app(svc), client=("192.168.1.50", 40000))
    setup = re.search(r"configuration : (\S+)", capsys.readouterr().out).group(1)
    r = client.post("/api/setup", json={"token": setup, "username": "admin", "password": PW})
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = client.get("/api/session").json()["csrf"]
    return client, svc, path


@pytest.fixture
def ui(env: Env, capsys):
    return (*build_ui(env, capsys, bare_config(env.tmp)), env)


def generate(client) -> str:
    r = client.post("/api/identity/certificate", json={"password": PW})
    assert r.status_code == 200, r.text
    return r.json()["thumbprint"]


def connect(client, **over):
    body = {"tenant_id": TENANT, "client_id": CLIENT, "password": PW, **over}
    return client.post("/api/identity/connect", json=body)


# ------------------------------------------------------------------ storage and start-up
def test_config_without_connection_is_valid_but_unconfigured(tmp_path):
    cfg = load_config(write_config(tmp_path, bare_config(tmp_path)))
    assert not cfg.configured and cfg.tenant_id is None
    with pytest.raises(ConfigError, match="pas encore connecté"):
        TokenProvider(cfg)


def test_half_a_connection_is_refused(tmp_path):
    data = bare_config(tmp_path)
    data["tenant_id"] = TENANT
    with pytest.raises(ConfigError, match="vont ensemble"):
        load_config(write_config(tmp_path, data))


def test_stored_identity_is_used_and_config_yaml_wins(tmp_path):
    data_dir = tmp_path / "data"
    cert_id = identity.generate_certificate(data_dir)
    identity.activate(data_dir, TENANT, CLIENT, cert_id)

    cfg = load_config(write_config(tmp_path, bare_config(tmp_path)))
    assert cfg.configured and cfg.tenant_id == TENANT and cfg.client_id == CLIENT
    TokenProvider(cfg)  # the key pair is readable and well formed

    cfg = load_config(write_config(tmp_path, make_config(tmp_path)))
    assert cfg.tenant_id != TENANT and cfg.auth.type == "secret"


def test_new_certificate_leaves_the_active_one_alone(tmp_path):
    first = identity.generate_certificate(tmp_path)
    identity.activate(tmp_path, TENANT, CLIENT, first)
    second = identity.generate_certificate(tmp_path)
    third = identity.generate_certificate(tmp_path)  # replaces the one that was waiting
    certs = {p.name for p in (tmp_path / "identity" / "certs").iterdir()}
    assert certs == {first, third} and second not in certs
    identity.activate(tmp_path, TENANT, CLIENT, third)  # the old private key goes away
    assert [p.name for p in (tmp_path / "identity" / "certs").iterdir()] == [third]


def test_damaged_identity_says_how_to_recover(tmp_path):
    (tmp_path / "identity").mkdir()
    (tmp_path / "identity" / "identity.json").write_text('{"cert": "../../x"}', encoding="utf-8")
    with pytest.raises(ConfigError, match="identity reset"):
        identity.active(tmp_path)


@pytest.mark.parametrize("bad", ["", "common", "contoso.onmicrosoft.com", "../x", "0" * 8, "00000000-0000-0000-0000-000000000000", TENANT + "/x"])  # fmt: skip
def test_identifiers_must_be_plain_guids(bad):
    with pytest.raises(ValueError):
        identity.check_guid(bad, "tenant")


# ------------------------------------------------------------------------------ web
def test_first_connection(ui):
    client, svc, path, env = ui
    assert client.get("/api/session").json()["configured"] is False
    state = client.get("/api/identity").json()
    assert state["configured"] is False and state["source"] is None and state["pending"] is None
    assert connect(client).status_code == 409  # no certificate yet

    thumbprint = generate(client)
    public = client.get("/api/identity/certificate.cer")
    assert public.status_code == 200 and public.content.startswith(b"-----BEGIN CERTIFICATE-----")
    assert b"PRIVATE" not in public.content

    r = connect(client, tenant_id=TENANT.upper())
    assert r.status_code == 200, r.text
    assert svc.cfg.configured and svc.cfg.tenant_id == TENANT  # applied without a restart
    state = client.get("/api/identity").json()
    assert state["source"] == "web" and state["certificate"]["thumbprint"] == thumbprint
    assert state["pending"] is None
    assert load_config(path).client_id == CLIENT  # and still there after one
    assert "identity_connected" in (env.tmp / "data" / "audit" / "journal.jsonl").read_text("utf-8")


def test_private_key_is_never_sent(ui):
    client, _, _, env = ui
    generate(client)
    connect(client)
    key = next((env.tmp / "data" / "identity" / "certs").glob("*/key.pem")).read_text("utf-8")
    secret = key.splitlines()[1]
    for url in ("/api/identity", "/api/identity/certificate.cer", "/api/settings", "/api/journal"):
        assert secret not in client.get(url).text, url
    log = (env.tmp / "data" / "audit" / "journal.log").read_text("utf-8")
    assert secret not in log and "PRIVATE" not in log


def test_refused_by_microsoft_changes_nothing(env: Env, capsys):
    def refuse(cfg):
        raise GraphUnauthorized(401, "invalid_client", "AADSTS700027: signature invalide")

    client, svc, path = build_ui(env, capsys, bare_config(env.tmp), token=refuse)
    generate(client)
    r = connect(client)
    assert r.status_code == 400
    assert "certificat n'est pas reconnu" in r.json()["detail"].lower()
    assert not svc.cfg.configured and identity.active(env.tmp / "data") is None
    assert not load_config(path).configured


def test_every_change_asks_for_the_password(ui):
    client, svc, _, _ = ui
    bad = {"password": "nope"}
    assert client.post("/api/identity/certificate", json=bad).status_code == 403
    generate(client)
    assert connect(client, password="nope").status_code == 403
    assert client.post("/api/identity/renew", json=bad).status_code == 403
    assert not svc.cfg.configured


def test_needs_a_session_and_a_csrf_token(ui):
    client, _, _, _ = ui
    del client.headers["X-CSRF-Token"]
    assert client.post("/api/identity/certificate", json={"password": PW}).status_code == 403
    client.cookies.clear()
    assert client.get("/api/identity").status_code == 401
    assert client.get("/api/identity/certificate.cer").status_code == 401


def test_tenant_and_application_are_locked_once_connected(ui):
    client, svc, _, env = ui
    generate(client)
    assert connect(client).status_code == 200
    generate(client)
    other = connect(client, tenant_id=CLIENT, client_id=TENANT)
    assert other.status_code == 409 and "identity reset" in other.json()["detail"]
    assert svc.cfg.tenant_id == TENANT and identity.active(env.tmp / "data")["client_id"] == CLIENT


def test_renewal_keeps_the_mode_and_the_old_certificate_until_accepted(env: Env, capsys):
    accepted = {"ok": True}

    def token(cfg):
        if not accepted["ok"]:
            raise GraphUnauthorized(401, "invalid_client", "AADSTS700027")
        return fake_token(cfg)

    client, svc, _ = build_ui(env, capsys, bare_config(env.tmp), token=token)
    old = generate(client)
    connect(client)
    svc.change_mode("copy", "recycle_bin", 5, "admin")
    new = generate(client)
    accepted["ok"] = False
    assert client.post("/api/identity/renew", json={"password": PW}).status_code == 400
    assert client.get("/api/identity").json()["certificate"]["thumbprint"] == old
    accepted["ok"] = True
    assert client.post("/api/identity/renew", json={"password": PW}).status_code == 200
    assert client.get("/api/identity").json()["certificate"]["thumbprint"] == new
    assert svc.cfg.effective_mode == "copy" and svc.cfg.auth.cert_path.find(new) > 0


def test_giving_up_a_renewal(ui):
    client, _, _, _ = ui
    old = generate(client)
    connect(client)
    generate(client)
    assert client.delete("/api/identity/certificate").status_code == 200
    state = client.get("/api/identity").json()
    assert state["pending"] is None and state["certificate"]["thumbprint"] == old


def test_first_connection_starts_in_simulation_with_nothing_authorised(env: Env, capsys):
    client, svc, _ = build_ui(env, capsys, bare_config(env.tmp, mode="live"))
    env.db.set_meta("deletions_confirmed", "1")
    generate(client)
    assert connect(client).status_code == 200
    assert svc.cfg.effective_mode == "dry-run" and not svc.cfg.deletions_allowed
    assert env.db.get_meta("deletions_confirmed") == "0"


def test_connection_from_config_yaml_is_read_only(env: Env, capsys):
    data = make_config(env.tmp)
    data["web"] = {"enabled": True}
    client, svc, _ = build_ui(env, capsys, data)
    state = client.get("/api/identity").json()
    assert state["source"] == "config" and state["configured"]
    pw = {"password": PW}
    assert client.post("/api/identity/certificate", json=pw).status_code == 409
    assert connect(client).status_code == 409
    assert client.post("/api/identity/renew", json=pw).status_code == 409
    assert client.delete("/api/identity/certificate").status_code == 409
    assert client.get("/api/identity/certificate.cer").status_code == 409
    assert not (env.tmp / "data" / "identity").exists()
    tested = client.post("/api/identity/test").json()
    assert tested["ok"] and any("jeton obtenu" in c["text"] for c in tested["checks"])


def test_nothing_runs_before_the_connection(ui):
    client, _, _, _ = ui
    assert client.post("/api/run").status_code == 409
    assert client.post("/api/sync").status_code == 409
    r = client.post(
        "/api/settings/discover", json={"url": "https://contoso.sharepoint.com/sites/x"}
    )
    assert r.status_code == 409
    assert client.post("/api/identity/test").status_code == 409
    assert client.get("/api/overview").status_code == 200
    assert client.get("/api/settings").status_code == 200


# ------------------------------------------------------------------------------ CLI
def test_cli_shows_and_resets(tmp_path, capsys):
    data_dir = tmp_path / "data"
    path = write_config(tmp_path, bare_config(tmp_path))
    cert_id = identity.generate_certificate(data_dir)
    identity.activate(data_dir, TENANT, CLIENT, cert_id)
    assert main(["-c", str(path), "identity", "show"]) == 0
    assert TENANT in capsys.readouterr().out
    assert main(["-c", str(path), "identity", "reset"]) == 2  # asks to confirm
    assert identity.active(data_dir)
    assert main(["-c", str(path), "identity", "reset", "--yes"]) == 0
    assert not (data_dir / "identity").exists()
    assert main(["-c", str(path), "auth-check"]) == 2
    assert "pas encore connecté" in capsys.readouterr().out


def test_cli_reset_leaves_config_yaml_connections_alone(tmp_path, capsys):
    path = write_config(tmp_path, make_config(tmp_path))
    assert main(["-c", str(path), "identity", "reset", "--yes"]) == 1
    assert "config.yaml" in capsys.readouterr().out
