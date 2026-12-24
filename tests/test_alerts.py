"""E-mail and ntfy alerts: settings, transport (against local fake servers), triggers, daily report."""

from __future__ import annotations

import email
import json
import re
import socket
import socketserver
import threading
from datetime import datetime, timedelta
from email import policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import yaml
from fastapi.testclient import TestClient

from sharecellar import alerts, incidents, notify
from sharecellar.config import AppConfig
from sharecellar.service import Service
from sharecellar.web.app import create_app

from .conftest import Env, make_config
from .test_incidents import add_run, broken_graph, service


# ------------------------------------------------------------------ fake servers
class _Smtp(socketserver.StreamRequestHandler):
    def reply(self, line: str) -> None:
        self.wfile.write((line + "\r\n").encode())

    def handle(self) -> None:
        self.reply("220 test")
        while line := self.rfile.readline().decode().strip():
            verb = line.split(" ", 1)[0].upper()
            if verb == "DATA":
                self.reply("354 go")
                data = b""
                while (part := self.rfile.readline()) != b".\r\n":
                    data += part
                self.server.got.append(email.message_from_bytes(data, policy=policy.default))
                self.reply("250 ok")
            elif verb == "QUIT":
                self.reply("221 bye")
                return
            else:
                self.reply("250 ok")


class _Ntfy(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.got.append((self.headers.get("Authorization"), json.loads(body)))
        self.send_response(self.server.status)
        self.end_headers()

    def log_message(self, *_args: object) -> None:
        pass


def _serve(server):
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture
def smtp():
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Smtp)
    server.daemon_threads = True
    server.got = []
    yield _serve(server)
    server.shutdown()
    server.server_close()


@pytest.fixture
def ntfy():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Ntfy)
    server.got, server.status = [], 200
    yield _serve(server)
    server.shutdown()
    server.server_close()


def both(smtp, ntfy, **over) -> dict:
    return {
        "name": "Client Démo",
        "email": {
            "enabled": True,
            "host": "127.0.0.1",
            "port": smtp.server_address[1],
            "security": "none",
            "sender": "nas@example.org",
            "recipients": ["support@example.org"],
        },
        "ntfy": {
            "enabled": True,
            "url": f"http://127.0.0.1:{ntfy.server_address[1]}",
            "topic": "sharecellar-test",
        },
        **over,
    }


@pytest.fixture
def sent(env: Env, monkeypatch) -> list[notify.Message]:
    """Alerts switched on, and every message kept instead of being sent."""
    notify.save(env.cfg.data_dir, notify.Settings(ntfy={"enabled": True, "topic": "t"}))
    out: list[notify.Message] = []
    monkeypatch.setattr(notify, "send", lambda settings, channel, msg: out.append(msg))
    return out


# ---------------------------------------------------------------------- settings
def test_secrets_are_kept_but_never_follow_a_new_address():
    current = notify.Settings(
        email={"host": "smtp.example.org", "username": "nas", "password": "p1"},
        ntfy={"url": "https://ntfy.example.org", "token": "t1"},
    )
    page = current.model_dump()
    page["email"]["password"] = page["ntfy"]["token"] = None  # fields left empty
    kept = notify.merge(current, page)
    assert (kept.email.password, kept.ntfy.token) == ("p1", "t1")
    shown = notify.public(kept)
    assert shown["email"]["password_set"] and shown["ntfy"]["token_set"]
    assert "password" not in shown["email"] and "token" not in shown["ntfy"]

    for section, key, value in (
        ("email", "host", "smtp.evil.test"),
        ("ntfy", "url", "https://evil.test"),
    ):
        moved = json.loads(json.dumps(page))
        moved[section][key] = value
        with pytest.raises(notify.NotifyError, match="de nouveau"):
            notify.merge(current, moved)

    no_account = json.loads(json.dumps(page))
    no_account["email"]["username"] = ""
    no_account["ntfy"]["token"] = ""  # « supprimer le jeton »
    cleared = notify.merge(current, no_account)
    assert (cleared.email.password, cleared.ntfy.token) == ("", "")


@pytest.mark.parametrize(
    "change, expected",
    [
        ({"email": {"enabled": True}}, "serveur SMTP"),
        ({"email": {"enabled": True, "host": "h", "sender": "a@b.fr"}}, "destinataire"),
        (
            {"email": {"enabled": True, "host": "h", "sender": "a@b.fr", "recipients": ["c@d.fr"],
                       "security": "none", "username": "u", "password": "p"}},
            "sans chiffrement",
        ),
        ({"ntfy": {"enabled": True, "topic": "a b"}}, "sujet"),
        ({"ntfy": {"enabled": True, "topic": "ok", "url": "file:///etc"}}, "https://"),
        ({"daily_report": True}, "activez"),
        ({"report_time": "25:00"}, "HH:MM"),
    ],
)  # fmt: skip
def test_a_channel_that_could_not_work_is_refused(change, expected):
    with pytest.raises(notify.NotifyError, match=expected):
        notify.merge(notify.Settings(), change)


def test_settings_survive_a_restart(env: Env):
    assert notify.load(env.cfg.data_dir).enabled_channels() == []
    notify.save(env.cfg.data_dir, notify.Settings(name="X", ntfy={"enabled": True, "topic": "t"}))
    assert notify.load(env.cfg.data_dir).enabled_channels() == ["ntfy"]


# --------------------------------------------------------------------- transport
def test_the_message_reaches_both_channels(env: Env, smtp, ntfy):
    settings = notify.merge(
        notify.Settings(),
        both(smtp, ntfy) | {"ntfy": {**both(smtp, ntfy)["ntfy"], "token": "jeton"}},
    )
    msg = notify.Message("Objet accentué : échec", "Détail à lire.", urgent=True)
    assert alerts.deliver(env.db, settings, msg) == {}
    mail = smtp.got[0]
    assert mail["Subject"] == msg.subject and mail["To"] == "support@example.org"
    assert "Détail à lire." in mail.get_content()
    auth, payload = ntfy.got[0]
    assert auth == "Bearer jeton"
    assert (payload["topic"], payload["title"], payload["priority"]) == (
        "sharecellar-test",
        msg.subject,
        4,
    )


def test_a_failed_send_is_remembered_until_one_succeeds(env: Env, smtp, ntfy):
    settings = notify.merge(notify.Settings(), both(smtp, ntfy))
    ntfy.status = 403
    failed = alerts.deliver(env.db, settings, notify.Message("s", "b"))
    assert list(failed) == ["ntfy"] and "403" in failed["ntfy"]
    assert len(smtp.got) == 1  # one channel failing does not stop the other
    assert list(alerts.send_errors(env.db)) == ["ntfy"]
    ntfy.status = 200
    alerts.deliver(env.db, settings, notify.Message("s", "b"))
    assert alerts.send_errors(env.db) == {}


def test_an_unreachable_server_gives_a_reason_not_a_crash():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    settings = notify.Settings(
        ntfy={"enabled": True, "topic": "t", "url": f"http://127.0.0.1:{port}"}
    )
    with pytest.raises(notify.NotifyError):
        notify.send(settings, "ntfy", notify.Message("s", "b"))


# ---------------------------------------------------------------------- triggers
def test_a_run_that_cannot_start_and_a_failed_inventory_are_announced(env: Env, sent):
    with pytest.raises(RuntimeError):
        service(env, broken_graph).run_now("schedule")
    with pytest.raises(RuntimeError):
        service(env, broken_graph).sync_only()
    assert [m.subject for m in sent] == [
        "ShareCellar : le passage n'a pas pu démarrer",
        "ShareCellar : l'inventaire a échoué",
    ]
    assert all(m.urgent and "certificat introuvable" in m.body for m in sent)


def test_a_run_that_goes_well_says_nothing(env: Env, sent):
    service(env).run_now("schedule")
    assert sent == []


@pytest.mark.parametrize(
    "status, errors, expected_stop, subject",
    [
        ("failed", 0, False, "en échec"),
        ("stopped", 0, False, "arrêté avant la fin"),
        ("stopped", 0, True, None),
        ("ok", 2, False, "avec des erreurs"),
        ("ok", 0, False, None),
    ],
)
def test_which_runs_are_announced(env: Env, sent, status, errors, expected_stop, subject):
    run = add_run(env, status, note="la raison")
    env.db.execute("UPDATE runs SET errors=? WHERE id=?", (errors, run))
    service(env).alerts.run_finished(run, expected_stop=expected_stop)
    assert [subject in m.subject for m in sent] == ([True] if subject else [])


def test_the_emergency_stop_is_not_an_alert(env: Env, sent):
    (env.tmp / "STOP").write_text("", encoding="utf-8")
    service(env).run_now("manual")
    assert env.db.one("SELECT status FROM runs")["status"] == "stopped" and sent == []


def test_an_interrupted_run_is_closed_and_announced(env: Env, sent):
    dead = env.db.insert(
        "INSERT INTO runs(started_at, mode, trigger, status) VALUES ('2000-01-01T00:00:00Z','live','schedule','running')"
    )
    service(env).run_now("manual")
    row = env.db.one("SELECT status, note, finished_at FROM runs WHERE id=?", (dead,))
    assert row["status"] == "failed" and "interrompu" in row["note"] and row["finished_at"]
    assert [m.subject for m in sent] == [f"ShareCellar : passage {dead} interrompu"]
    assert (
        incidents.last_failure(env.db)["resolved"] is True
    )  # the run that followed made up for it


def test_nothing_is_sent_when_no_channel_is_on(env: Env, monkeypatch):
    monkeypatch.setattr(notify, "send", lambda *a: pytest.fail("sent"))
    with pytest.raises(RuntimeError):
        service(env, broken_graph).run_now()


def test_a_broken_settings_file_never_hides_the_original_error(env: Env):
    (env.tmp / "data" / notify.SETTINGS_FILE).write_text("{", encoding="utf-8")
    with pytest.raises(RuntimeError, match="introuvable"):
        service(env, broken_graph).run_now()


# ---------------------------------------------------------------------- periodic
def at(hour: int, day: int = 0) -> datetime:
    return datetime(2030, 3, 10, hour, 0).astimezone() + timedelta(days=day)


def test_the_certificate_warns_once_at_each_step(env: Env, sent, monkeypatch):
    left = {"days": 59}
    monkeypatch.setattr(
        incidents,
        "certificate_status",
        lambda cfg, now=None: {
            "readable": True,
            "expires": "2030-05-01T00:00:00Z",
            "expired": left["days"] < 0,
            "days_left": max(left["days"], 0),
            "warn": True,
        },
    )
    tool = service(env).alerts
    for days in (59, 58, 31, 29, 28, 13, 6, 0, -1, -2):
        left["days"] = days
        tool.tick(now=at(9))
    assert [m.subject.split(" : ")[1] for m in sent] == [
        "certificat à renouveler (59 jour(s))",
        "certificat à renouveler (29 jour(s))",
        "certificat à renouveler (13 jour(s))",
        "certificat à renouveler (6 jour(s))",
        "certificat à renouveler (0 jour(s))",
        "certificat expiré",
    ]


def daily_on(env: Env) -> None:
    notify.save(
        env.cfg.data_dir,
        notify.Settings(daily_report=True, ntfy={"enabled": True, "topic": "t"}),
    )


def test_the_report_goes_out_once_a_day_at_the_chosen_time(env: Env, sent):
    daily_on(env)
    (env.tmp / "archive").mkdir()
    tool = service(env).alerts
    tool.tick(now=at(6))
    assert sent == []
    tool.tick(now=at(7))
    tool.tick(now=at(15))
    assert len(sent) == 1 and "tout va bien" in sent[0].subject and not sent[0].urgent
    tool.tick(now=at(8, day=1))
    assert len(sent) == 2
    (env.tmp / "archive").rmdir()
    tool.tick(now=at(8, day=2))
    assert (
        "à vérifier" in sent[2].subject
        and "- Le dossier d'archive est inaccessible." in sent[2].body
    )


def test_a_report_that_cannot_be_sent_is_retried_an_hour_later(env: Env, monkeypatch):
    daily_on(env)
    tries: list[int] = []

    def down(*_a):
        tries.append(1)
        raise notify.NotifyError("panne")

    monkeypatch.setattr(notify, "send", down)
    tool = service(env).alerts
    tool.tick(now=at(8))
    tool.tick(now=at(8) + timedelta(minutes=10))
    tool.tick(now=at(9))
    assert len(tries) == 2


def test_the_report_counts_but_never_names_files(env: Env):
    env.cfg.defaults.mode = "copy"
    svc = service(env)
    svc.run_now("schedule")
    add_run(env, "failed", note="disque plein")
    report = svc.alerts.report(notify.Settings(name="Client Démo"), next_run=svc.next_run())
    assert report.subject.startswith("ShareCellar — Client Démo : rapport du ")
    assert report.subject.endswith("à vérifier") and report.urgent
    assert "disque plein" in report.body and "2 passage(s)" in report.body
    assert "Copiés sur le NAS, encore dans SharePoint : 2 fichier(s)" in report.body
    assert "contrat" not in report.body and "vieux" not in report.body


# --------------------------------------------------------------------------- web
PW = "correct horse battery"


@pytest.fixture
def web(env: Env, capsys):
    data = make_config(env.tmp, mode="copy")
    data["web"] = {"enabled": True}
    cfg_path = env.tmp / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(data), encoding="utf-8")
    svc = Service(AppConfig.model_validate(data), db=env.db, audit=env.audit,
                  graph_factory=lambda c: env.graph, config_path=cfg_path)  # fmt: skip
    app = create_app(svc)
    token = re.search(r"configuration : (\S+)", capsys.readouterr().out).group(1)
    client = TestClient(app, client=("192.168.1.50", 40000))
    client.post("/api/setup", json={"token": token, "username": "admin", "password": PW})
    client.headers["X-CSRF-Token"] = client.get("/api/session").json()["csrf"]
    return client, svc


def test_save_test_and_read_back_from_the_page(web, smtp, ntfy):
    client, svc = web
    body = both(smtp, ntfy, daily_report=True, report_time="07:30")
    body["ntfy"]["token"] = "jeton-secret"
    r = client.put("/api/notifications", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["ntfy"]["token_set"] and "jeton-secret" not in r.text
    assert "jeton-secret" not in client.get("/api/notifications").text

    assert client.post("/api/notifications/test", json={"channel": "email"}).status_code == 200
    assert smtp.got[0]["Subject"].endswith("(test)") and ntfy.got == []

    ntfy.status = 500
    r = client.post("/api/notifications/test", json={"channel": "ntfy"})
    assert r.status_code == 502 and "500" in r.json()["detail"]
    assert "ntfy" in client.get("/api/overview").json()["notify_errors"]
    body["ntfy"] = {**body["ntfy"], "enabled": False, "token": None}
    client.put("/api/notifications", json=body)  # changing the channel forgets its old error
    assert client.get("/api/overview").json()["notify_errors"] == {}
    assert client.post("/api/notifications/test", json={"channel": "ntfy"}).status_code == 409


def test_the_page_refuses_bad_settings_and_forged_requests(web):
    client, _ = web
    r = client.put("/api/notifications", json={"daily_report": True})
    assert r.status_code == 422 and "activez" in r.json()["detail"]
    assert client.put("/api/notifications", json={"autre": 1}).status_code == 422
    del client.headers["X-CSRF-Token"]
    assert client.put("/api/notifications", json={}).status_code == 403
    client.cookies.clear()
    assert client.get("/api/notifications").status_code == 401
