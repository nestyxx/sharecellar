from pathlib import Path

from sharecellar import testdata
from sharecellar.engine.inventory import ensure_libraries, sync_library
from sharecellar.testing.fakegraph import FakeGraph

from .conftest import SITE, Env


def test_generator_refuses_read_only_client():
    g = FakeGraph(read_only=True)
    d = g.add_site(SITE, "x", ["Documents"])["Documents"]
    try:
        testdata.generate(g, d, testdata.default_specs())
    except PermissionError:
        return
    raise AssertionError("read-only client must be refused")


def test_generated_dataset_is_picked_up_correctly(env: Env):
    g = FakeGraph(read_only=False)
    drive = g.add_site(SITE, "Compta", ["Documents"])["Documents"]
    n = testdata.generate(g, drive, testdata.default_specs(), checkout=g.checkout_item)
    assert n == len(testdata.default_specs())
    assert testdata.generate(g, drive, testdata.default_specs()) == 0  # idempotent
    env.graph = g  # use the generated site for the engine
    lib = ensure_libraries(env.cfg, env.db, g)[0]
    sync_library(env.cfg, env.db, g, lib)
    from sharecellar.engine import planner

    plan = planner.build_plan(env.cfg, env.db, [lib])
    paths = {c.path.split("/", 1)[1] for c in plan.candidates}
    assert "Contrats/Contrat 2019 – final (v2).docx" in paths
    assert "Contrats/Contrat récent.docx" not in paths  # too recent
    assert "Divers/notes.one" not in paths  # glob exclusion
    # Delta does not report the checked-out state (verified on a real tenant), so the plan lists
    # the file; the archiver re-reads the live item and refuses it before touching anything.
    assert "Divers/verrouillé.docx" in paths
    env.archiver("copy").run()
    assert "skipped:checked_out" in env.actions()
    assert not any(
        p.name.startswith("verrouill") for p in Path(env.cfg.destination.root).rglob("*")
    )
