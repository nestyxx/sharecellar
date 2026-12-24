"""Archive layout (root of the chosen folder), readable logs/ folder, web-managed settings."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from sharecellar.auditlog import AuditLog
from sharecellar.config import AppConfig, ConfigError, load_config
from sharecellar.service import Service
from sharecellar.testing.fakegraph import years_ago
from sharecellar.util import utcnow
from tests.conftest import SITE, Env, make_config

OLD = "Clients/contrat 2019.docx"


def cfg_with(tmp: Path, sites: list[dict]) -> dict:
    raw = make_config(tmp)
    raw["sites"] = sites
    return raw


# ------------------------------------------------------------------ layout
def test_even_a_single_site_has_its_own_folder(env: Env):
    env.archiver("copy").run()
    root = Path(env.cfg.destination.root) / "Compta"
    assert (root / "Clients" / "contrat 2019.docx").is_file()  # no <library>/ level for Documents
    # the archive tree is exactly the SharePoint tree: descriptions live in a hidden folder
    assert not list(root.rglob("*.scmeta.json"))
    hidden = Path(env.cfg.destination.root) / ".sharecellar" / "metadata" / "Compta"
    assert (hidden / "Clients" / "contrat 2019.docx.json").is_file()
    assert (env.audit.dir / "journal.log").is_file() and (env.audit.dir / "journal.jsonl").is_file()


def test_sidecars_can_stay_beside_the_files(env: Env):
    env.archiver("copy", destination__sidecars="beside").run()
    root = Path(env.cfg.destination.root) / "Compta"
    assert (root / "Clients" / "contrat 2019.docx.scmeta.json").is_file()


def test_several_sites_each_get_their_own_folder(tmp_path):
    raw = cfg_with(tmp_path, [
        {"url": SITE, "libraries": [{"name": "Documents"}]},
        {"url": "https://contoso.sharepoint.example/sites/RH", "libraries": [{"name": "Documents"}]},
    ])  # fmt: skip
    cfg = AppConfig.model_validate(raw)
    assert cfg.archive_parts(cfg.sites[0], cfg.sites[0].libraries[0]) == ["Compta"]
    assert cfg.archive_parts(cfg.sites[1], cfg.sites[1].libraries[0]) == ["RH"]


def test_explicit_folders_and_several_libraries(tmp_path):
    raw = cfg_with(tmp_path, [{
        "url": SITE, "folder": "Compta et finance",
        "libraries": [{"name": "Documents", "folder": "Courant"}, {"name": "Factures"}],
    }])  # fmt: skip
    cfg = AppConfig.model_validate(raw)
    s = cfg.sites[0]
    assert cfg.archive_parts(s, s.libraries[0]) == ["Compta et finance", "Courant"]
    assert cfg.archive_parts(s, s.libraries[1]) == ["Compta et finance", "Factures"]


def test_two_libraries_can_never_share_a_folder(tmp_path):
    raw = cfg_with(tmp_path, [
        {"url": SITE, "folder": "Commun", "libraries": [{"name": "Documents"}]},
        {"url": "https://contoso.sharepoint.example/sites/RH", "folder": "Commun", "libraries": [{"name": "Documents"}]},
    ])  # fmt: skip
    with pytest.raises(ValueError, match="même dossier du NAS"):
        AppConfig.model_validate(raw)
    nested = cfg_with(tmp_path, [
        {"url": SITE, "folder": "RH/Ancien", "libraries": [{"name": "Documents"}]},
        {"url": "https://contoso.sharepoint.example/sites/RH", "folder": "RH", "libraries": [{"name": "Documents"}]},
    ])  # fmt: skip
    with pytest.raises(ValueError, match="même dossier du NAS"):
        AppConfig.model_validate(nested)


@pytest.mark.parametrize(
    "bad", ["../x", "a/../b", "logs", "Logs/sub", ".sharecellar", "c:bad", "a?b"]
)
def test_unsafe_or_reserved_folders_are_refused(tmp_path, bad):
    raw = cfg_with(tmp_path, [{"url": SITE, "folder": bad, "libraries": [{"name": "Documents"}]}])
    with pytest.raises(ValueError):
        AppConfig.model_validate(raw)


def test_a_sharepoint_folder_named_logs_does_not_mix_with_our_logs(env: Env):
    env.graph.add_file(
        env.drive, "logs/ancien.txt", b"x" * 50, modified=utcnow().replace(year=utcnow().year - 6)
    )
    env.archiver("copy").run()
    root = Path(env.cfg.destination.root)
    assert (root / "Compta" / "logs" / "ancien.txt").is_file()
    assert not (root / "logs" / "ancien.txt").exists()


def test_adding_a_site_or_a_library_never_moves_the_others(tmp_path):
    one = AppConfig.model_validate(make_config(tmp_path))
    raw = cfg_with(tmp_path, [
        {"url": SITE, "label": "Autre nom", "libraries": [{"name": "Documents"}, {"name": "Factures"}]},
        {"url": "https://contoso.sharepoint.example/sites/RH", "libraries": [{"name": "Documents"}]},
    ])  # fmt: skip
    more = AppConfig.model_validate(raw)
    before = one.archive_parts(one.sites[0], one.sites[0].libraries[0])
    s = more.sites[0]
    assert more.archive_parts(s, s.libraries[0]) == before == ["Compta"]  # the label does not count
    assert more.archive_parts(s, s.libraries[1]) == ["Compta", "Factures"]


def test_a_folder_named_like_another_library_is_kept_apart(tmp_path, env: Env):
    data = env.cfg.model_dump()
    data["sites"][0]["libraries"].append({"name": "Factures"})
    env.cfg = AppConfig.model_validate(data)
    env.graph.add_site(SITE, "Compta", ["Documents", "Factures"])
    drives = {d["name"]: d["id"] for d in env.graph.list_drives(env.graph.resolve_site(SITE)["id"])}
    env.graph.add_file(drives["Documents"], "Factures/a.pdf", b"a" * 90, modified=years_ago(6))
    env.archiver("copy").run()
    root = Path(env.cfg.destination.root) / "Compta"
    assert (root / "Factures (SharePoint)" / "a.pdf").is_file()


# -------------------------------------------------------------------- logs
def test_logs_are_readable_and_grouped(env: Env):
    env.archiver("copy").run()
    logs = env.audit.dir
    text = (logs / "journal.log").read_text(encoding="utf-8")
    assert text.startswith("# Journal permanent")
    assert "--- 20" in text  # a day heading
    assert "Passage #1" in text and "terminé" in text
    assert "Copié" in text and "contrat 2019.docx" in text
    assert "run=" not in text and "[" not in text.split("\n")[3]  # no machine noise
    runs = list((logs / "runs").glob("*_run-001.log"))
    assert len(runs) == 1 and "Copié" in runs[0].read_text(encoding="utf-8")
    summary = (logs / "runs.log").read_text(encoding="utf-8")
    assert "Passage #1" in summary and "archivés" in summary and "copie" in summary


def test_logs_are_written_in_french(tmp_path):
    log = AuditLog(tmp_path / "logs")
    log.write("copied", path="a/b.docx", size=2048, run_id=3, mode="copy")
    log.write("skipped:pinned", path="c.docx", run_id=3)
    text = (tmp_path / "logs" / "journal.log").read_text(encoding="utf-8")
    assert "Copié" in text and "2,0 Ko" in text and "écarté" in text
    assert log.verify()[0]


def test_old_journal_location_is_migrated_with_its_chain(tmp_path):
    old = tmp_path / "_ShareCellar" / "journal"
    legacy = AuditLog(old)
    # recreate the pre-0.2 file names
    for _ in range(3):
        legacy.write("detected", path="x", size=1)
    (old / "journal.jsonl").rename(old / "audit.jsonl")
    (old / "journal.log").rename(old / "audit.log")
    new = AuditLog(tmp_path / "logs")
    assert not old.exists()  # emptied and removed
    assert new.verify() == (True, 3, "journal intact")
    new.write("detected", path="y")
    assert new.verify()[1] == 4
    assert "Détecté" in (tmp_path / "logs" / "journal.log").read_text(encoding="utf-8")


# ---------------------------------------------------------------- settings
def make_service(tmp_path: Path) -> Service:
    raw = make_config(tmp_path)
    raw["web"] = {"enabled": False, "language": "fr"}
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return Service(load_config(path), config_path=path)


def test_settings_are_saved_apart_and_applied_without_restart(tmp_path):
    svc = make_service(tmp_path)
    assert svc.settings_source() == "file"
    cfg_before = svc.cfg
    svc.update_settings({"defaults": {"retention": "5y", "schedule": "30 3 * * 1"}}, "alice")
    assert svc.cfg is cfg_before and svc.cfg.defaults.retention == "5y"  # same object, updated
    assert svc.cfg.sites[0].url == SITE  # the sites were seeded, not lost
    saved = yaml.safe_load((tmp_path / "data" / "settings.yaml").read_text(encoding="utf-8"))
    assert saved["defaults"]["retention"] == "5y" and saved["sites"][0]["url"] == SITE
    # config.yaml is never touched, and a restart picks the saved settings up
    assert "5y" not in (tmp_path / "config.yaml").read_text(encoding="utf-8")
    assert load_config(tmp_path / "config.yaml").defaults.retention == "5y"
    assert svc.settings_source() == "web"
    assert any(r["action"] == "event:config_changed" for r in svc.audit.tail(5))


def test_settings_reject_bad_values_and_keep_the_old_ones(tmp_path):
    svc = make_service(tmp_path)
    with pytest.raises(ConfigError):
        svc.update_settings({"defaults": {"retention": "soon"}}, "alice")
    with pytest.raises(ConfigError):
        svc.update_settings({"defaults": {"schedule": "not a cron"}}, "alice")
    with pytest.raises(ConfigError):
        svc.update_settings({"auth": {"type": "secret"}}, "alice")  # not web-editable
    assert svc.cfg.defaults.retention == "3y"
    assert not (tmp_path / "data" / "settings.yaml").exists()


def test_the_overlay_cannot_touch_what_stays_in_config_yaml(tmp_path):
    svc = make_service(tmp_path)
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data" / "settings.yaml").write_text(
        yaml.safe_dump(
            {
                "defaults": {"retention": "7y", "min_size_bytes": 5},
                "safety": {"error_rate_threshold": 1},
            }
        ),
        encoding="utf-8",
    )
    cfg = load_config(tmp_path / "config.yaml")
    assert cfg.defaults.retention == "7y" and cfg.defaults.min_size_bytes == 0
    assert cfg.safety.error_rate_threshold == 0.2  # from config.yaml: the overlay cannot change it
    _ = svc


def test_a_disabled_site_is_neither_synced_nor_planned(tmp_path, env: Env):
    data = env.cfg.model_dump()
    data["sites"][0]["enabled"] = False
    cfg = AppConfig.model_validate(data)
    from sharecellar.engine.inventory import ensure_libraries

    assert ensure_libraries(cfg, env.db, env.graph) == []


def test_site_settings_round_trip_through_json_ready_dicts(tmp_path):
    svc = make_service(tmp_path)
    site = {"url": "https://contoso.sharepoint.example/sites/RH", "label": "Ressources humaines",
            "folder": "RH", "retention": "10y", "libraries": [{"name": "Documents", "retention": "12y"}]}  # fmt: skip
    first = svc.cfg.sites[0].model_dump(exclude_none=True, mode="json") | {"folder": "Compta"}
    svc.update_settings({"sites": [first, site]}, "alice")
    assert [s.folder for s in svc.cfg.sites] == ["Compta", "RH"]
    rh = svc.cfg.sites[1]
    assert str(svc.cfg.retention_for(rh, rh.libraries[0])).startswith("12")
    json.dumps(svc.cfg.model_dump(mode="json"))
