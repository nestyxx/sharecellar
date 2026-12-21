"""Optional tests against a REAL tenant. Skipped unless SHARECELLAR_IT_CONFIG is set.

Read-only by default. Writing tests additionally need SHARECELLAR_IT_ALLOW_WRITE=1 and a write
role on the test site. They only ever touch sites listed in that config file.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from sharecellar.config import load_config
from sharecellar.quickxorhash import quickxor_file
from sharecellar.service import Service

CONFIG = os.environ.get("SHARECELLAR_IT_CONFIG")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not CONFIG, reason="set SHARECELLAR_IT_CONFIG to run against a tenant"),
]


@pytest.fixture
def svc(tmp_path):
    cfg = load_config(CONFIG)
    cfg.data_dir = str(tmp_path / "data")
    cfg.destination.root = str(tmp_path / "archive")
    cfg.defaults.mode = "dry-run"
    return Service(cfg)


def test_sites_and_libraries_reachable_read_only(svc):
    assert svc.graph.read_only
    libs = svc.sync_only()
    assert libs, "no library resolved from the configuration"
    for lib in libs:
        n = svc.db.one("SELECT count(*) c FROM items WHERE library_id=?", (lib.id,))["c"]
        assert n >= 1


@pytest.mark.skipif(
    os.environ.get("SHARECELLAR_IT_ALLOW_WRITE") != "1", reason="write tests disabled"
)
def test_copy_mode_hashes_match_sharepoint(svc, tmp_path):
    """The key unknown: our quickXorHash must equal SharePoint's on real files."""
    svc.cfg.defaults.mode = "copy"
    svc.cfg.defaults.retention = "30d"
    svc._graph = None
    assert svc.run_now("it") is not None
    rows = svc.db.query("SELECT * FROM catalog WHERE state='stored'")
    assert rows, "nothing was copied; generate data with `sharecellar testdata` first"
    for r in rows:
        assert (
            quickxor_file(str(Path(svc.cfg.destination.root) / r["dest_rel_path"])) == r["quickxor"]
        )
