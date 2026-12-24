from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from sharecellar.auditlog import AuditLog
from sharecellar.config import AppConfig
from sharecellar.db import Database
from sharecellar.engine import approval
from sharecellar.engine.archiver import Archiver
from sharecellar.testing.fakegraph import FakeGraph, years_ago

SITE = "https://contoso.sharepoint.example/sites/Compta"


class Crash(BaseException):
    """Simulates the process being killed (not caught by ``except Exception``)."""


@dataclass
class Env:
    tmp: Path
    cfg: AppConfig
    db: Database
    audit: AuditLog
    graph: FakeGraph
    drive: str

    def archiver(self, mode: str | None = None, **cfg_over) -> Archiver:
        cfg = self.cfg
        if mode or cfg_over:
            data = cfg.model_dump()
            if mode:
                data["defaults"]["mode"] = mode
            for k, v in cfg_over.items():
                section, key = k.split("__")
                data[section][key] = v
            cfg = AppConfig.model_validate(data)
        self.graph.read_only = not cfg.deletions_allowed
        return Archiver(cfg, self.db, self.graph, self.audit)

    def confirm_deletions(self) -> None:
        self.db.set_meta("deletions_confirmed", "1")
        scope = {
            approval.library_key(s.url, lib.name): approval.scope_entry(self.cfg, self.db, s, lib)
            for s in self.cfg.sites
            for lib in s.libraries
        }
        self.db.set_meta(approval.META_KEY, json.dumps(scope))

    def actions(self) -> list[str]:
        return [
            r["action"]
            for r in reversed(self.audit.tail(10_000))
            if not r["action"].startswith("event:")
        ]


def make_config(tmp: Path, **defaults) -> dict:
    return {
        "tenant_id": "00000000-0000-0000-0000-000000000000",
        "client_id": "11111111-1111-1111-1111-111111111111",
        "auth": {"type": "secret", "client_secret_env": "SC_TEST_SECRET"},
        "data_dir": str(tmp / "data"),
        "destination": {"root": str(tmp / "archive"), "unc_prefix": r"\\NAS\Archives"},
        "defaults": {
            "retention": "3y",
            "mode": "dry-run",
            "max_deletions_per_run": 200,
            **defaults,
        },
        "safety": {
            "kill_switch_file": str(tmp / "STOP"),
            "allow_deletions": True,
            "deletion_method": "permanent",
            "error_rate_min_samples": 100,
        },  # fmt: skip
        "sites": [
            {
                "url": SITE,
                "libraries": [{"name": "Documents", "exclude": ["**/Modèles/**", "*.one"]}],
            }
        ],
        "web": {"enabled": False},
    }


@pytest.fixture
def env(tmp_path: Path) -> Env:
    cfg = AppConfig.model_validate(make_config(tmp_path))
    db = Database(tmp_path / "data" / "state.db")
    audit = AuditLog(tmp_path / "data" / "audit")
    graph = FakeGraph()
    drives = graph.add_site(SITE, "Compta", ["Documents"])
    d = drives["Documents"]
    old, new = years_ago(5), years_ago(0.2)
    graph.add_file(d, "Clients/contrat 2019.docx", b"old contract " * 5000, modified=old)
    graph.add_file(d, "Clients/devis récent.xlsx", b"new quote", modified=new)
    graph.add_file(d, "Archives/vieux.pdf", b"%PDF old " * 20000, modified=years_ago(8))
    graph.add_file(d, "Archives/Modèles/modele.dotx", b"template", modified=years_ago(9))
    graph.add_file(d, "notes.one", b"onenote", modified=years_ago(9))
    return Env(tmp_path, cfg, db, audit, graph, d)
