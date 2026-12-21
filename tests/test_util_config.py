from datetime import UTC, datetime

import pytest
import yaml

from sharecellar.auditlog import AuditLog
from sharecellar.config import ConfigError, load_config
from sharecellar.util import GlobSet, Retention, map_relative_path, sanitize_segment

from .conftest import make_config


def test_retention_cutoff_calendar():
    now = datetime(2026, 3, 31, tzinfo=UTC)
    assert Retention.parse("3y").cutoff(now) == datetime(2023, 3, 31, tzinfo=UTC)
    assert Retention.parse("1m").cutoff(now) == datetime(2026, 2, 28, tzinfo=UTC)
    assert Retention.parse("90d").cutoff(now) == datetime(2025, 12, 31, tzinfo=UTC)
    assert Retention.parse("1y").cutoff(datetime(2024, 2, 29, tzinfo=UTC)) == datetime(2023, 2, 28, tzinfo=UTC)


@pytest.mark.parametrize("bad", ["", "3", "abc", "0y", "-1y", "3 years"])
def test_retention_rejects(bad):
    with pytest.raises(ValueError):
        Retention.parse(bad)


def test_globs():
    g = GlobSet(["**/Modèles/**", "*.one", "Compta/*.tmp"])
    assert g.match("a/b/Modèles/x.docx")
    assert g.match("deep/er/notes.ONE")
    assert g.match("Compta/x.tmp")
    assert not g.match("Compta/sub/x.tmp")
    assert not g.match("a/b/c.docx")


def test_sanitize_and_path_limits():
    assert sanitize_segment('a<b>:"c"|d?*.txt') == "a_b___c__d__.txt"
    assert sanitize_segment("CON.txt") == "_CON.txt"
    assert sanitize_segment("trailing. ") == "trailing"
    parts = ["Dossier " * 12, "Sous dossier " * 12, "x" * 150 + ".pdf"]
    mapped = map_relative_path(parts, max_total=240)
    assert sum(len(p) for p in mapped) + len(mapped) - 1 <= 240
    assert mapped[-1].endswith(".pdf")


def test_unicode_is_normalised():
    nfd = "e\u0301te\u0301.txt"
    assert sanitize_segment(nfd) == "été.txt"


def test_config_errors_are_readable(tmp_path):
    bad = make_config(tmp_path)
    bad["defaults"]["retention"] = "three years"
    bad["sites"][0]["url"] = "http://nope"
    bad["auth"] = {"type": "certificate"}
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(bad), encoding="utf-8")
    with pytest.raises(ConfigError) as ei:
        load_config(p)
    msg = str(ei.value)
    assert "defaults.retention" in msg and "sites.0.url" in msg and "cert_path" in msg


def test_config_defaults_to_dry_run(tmp_path):
    data = make_config(tmp_path)
    data["defaults"].pop("mode")
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    cfg = load_config(p)
    assert cfg.effective_mode == "dry-run" and not cfg.deletions_allowed


def test_force_dry_run_env_wins(tmp_path, monkeypatch):
    data = make_config(tmp_path, mode="live")
    p = tmp_path / "c.yaml"
    p.write_text(yaml.safe_dump(data), encoding="utf-8")
    monkeypatch.setenv("SHARECELLAR_FORCE_DRY_RUN", "1")
    assert load_config(p).effective_mode == "dry-run"


def test_audit_chain_detects_tampering(tmp_path):
    log = AuditLog(tmp_path)
    for i in range(5):
        log.write("detected", path=f"f{i}", size=i)
    log.write("skipped:pinned", path="x")
    assert log.verify()[0]
    lines = (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()
    lines[2] = lines[2].replace('"size":2', '"size":3')
    (tmp_path / "audit.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    ok, _, msg = AuditLog(tmp_path).verify()
    assert not ok and "line 3" in msg


def test_audit_rejects_unknown_action(tmp_path):
    with pytest.raises(ValueError):
        AuditLog(tmp_path).write("weird")
