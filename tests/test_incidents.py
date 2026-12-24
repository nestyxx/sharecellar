"""The last failure and the certificate's expiry, as the overview shows them."""

from __future__ import annotations

from datetime import timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from sharecellar import incidents
from sharecellar.config import AppConfig
from sharecellar.service import Service
from sharecellar.util import iso, utcnow

from .conftest import Env, make_config


def add_run(env: Env, status: str, *, days_ago: float = 0, note: str | None = None) -> int:
    at = iso(utcnow() - timedelta(days=days_ago))
    return env.db.insert(
        "INSERT INTO runs(started_at, finished_at, mode, trigger, status, note) "
        "VALUES (?,?,'copy','schedule',?,?)",
        (at, at, status, note),
    )


def service(env: Env, graph_factory=None) -> Service:
    return Service(env.cfg, db=env.db, audit=env.audit, graph_factory=graph_factory or (lambda c: env.graph))  # fmt: skip


def broken_graph(cfg):
    raise RuntimeError("certificat introuvable")


def test_nothing_to_report(env: Env):
    add_run(env, "ok")
    assert incidents.last_failure(env.db) is None


@pytest.mark.parametrize("status", ["failed", "stopped"])
def test_failed_or_stopped_run_is_reported_until_a_run_succeeds(env: Env, status):
    run = add_run(env, status, days_ago=2, note="disque plein")
    seen = incidents.last_failure(env.db)
    assert (seen["kind"], seen["run_id"], seen["message"], seen["resolved"]) == (
        status,
        run,
        "disque plein",
        False,
    )
    add_run(env, "ok")
    assert incidents.last_failure(env.db)["resolved"] is True


def test_resolved_failure_is_forgotten_after_a_month(env: Env):
    add_run(env, "failed", days_ago=40)
    add_run(env, "ok")
    assert incidents.last_failure(env.db) is None


def test_an_old_failure_nothing_made_up_for_stays(env: Env):
    add_run(env, "failed", days_ago=40)
    assert incidents.last_failure(env.db)["resolved"] is False


def test_a_run_that_cannot_start_is_recorded_and_survives_a_restart(env: Env):
    svc = service(env, broken_graph)
    with pytest.raises(RuntimeError):
        svc.run_now("schedule")
    assert not svc.run_lock.locked()
    again = service(env)
    assert "certificat introuvable" in again.last_error
    seen = incidents.last_failure(env.db)
    assert (seen["kind"], seen["resolved"]) == ("not_started", False)
    again.run_now("manual")
    assert incidents.last_failure(env.db)["resolved"] is True


def test_a_successful_inventory_resolves_an_inventory_failure_only(env: Env):
    with pytest.raises(RuntimeError):
        service(env, broken_graph).sync_only()
    assert incidents.last_failure(env.db)["kind"] == "inventory"
    service(env).sync_only()
    assert incidents.last_failure(env.db)["resolved"] is True
    with pytest.raises(RuntimeError):
        service(env, broken_graph).run_now()
    service(env).sync_only()
    assert incidents.last_failure(env.db)["resolved"] is False


def test_an_open_failure_wins_over_a_newer_resolved_one(env: Env):
    run = add_run(env, "failed", days_ago=1)
    incidents.record_error(env.db, "inventory", "réseau coupé")
    incidents.resolve_inventory_error(env.db)
    assert incidents.last_failure(env.db)["run_id"] == run


# ----------------------------------------------------------------- certificate
def cert_config(env: Env, days: float) -> AppConfig:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test")])
    now = utcnow()
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=800))
        .not_valid_after(now + timedelta(days=days))
        .sign(key, hashes.SHA256())
    )
    path = env.tmp / "cert.pem"
    path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    data = make_config(env.tmp)
    data["auth"] = {"type": "certificate", "cert_path": str(path), "key_path": str(path)}
    return AppConfig.model_validate(data)


@pytest.mark.parametrize(
    ("days", "warn", "expired", "days_left"),
    [
        (365, False, False, 364),
        (60.5, False, False, 60),
        (59.5, True, False, 59),
        (0.5, True, False, 0),
        (-3, True, True, 0),
    ],
)
def test_certificate_expiry(env: Env, days, warn, expired, days_left):
    status = incidents.certificate_status(cert_config(env, days))
    assert (status["warn"], status["expired"], status["days_left"]) == (warn, expired, days_left)


def test_unreadable_certificate_is_flagged(env: Env):
    cfg = cert_config(env, 365)
    (env.tmp / "cert.pem").write_text("pas un certificat")
    assert incidents.certificate_status(cfg)["readable"] is False


def test_no_expiry_with_a_client_secret(env: Env):
    assert incidents.certificate_status(env.cfg) is None
