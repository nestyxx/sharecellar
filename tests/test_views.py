"""Long lists come page by page, and what the interface keeps in memory follows every change."""

from __future__ import annotations

from sharecellar.auditlog import AuditLog
from sharecellar.engine import planner
from sharecellar.web.views import by_folder

from .conftest import Env
from .test_web import _login, web  # noqa: F401 - fixture


def test_by_folder_counts_sub_folders_in_their_parents():
    files = [("a/b/x", 1), ("a/y", 2), ("z", 4)]
    assert by_folder(files) == {"a": [2, 3], "a/b": [1, 1]}


def test_lists_are_paged_without_gap_or_repeat(web):  # noqa: F811
    client, svc, token, _ = web
    _login(client, svc, token)
    lib = svc.db.one("SELECT id FROM libraries")["id"]

    for url, key in ((f"/api/tree?library_id={lib}", "path"), (f"/api/old?library_id={lib}", "path"),
                     ("/api/plan?x=1", "path")):  # fmt: skip
        whole = client.get(url + "&limit=500").json()
        total = whole.get("total", whole.get("count"))
        assert total == len(whole["items"]) >= 2
        pages = []
        for offset in range(total):
            page = client.get(f"{url}&limit=1&offset={offset}").json()
            assert len(page["items"]) == 1
            pages += page["items"]
        assert [i[key] for i in pages] == [i[key] for i in whole["items"]]


def test_a_new_rule_or_a_removed_file_is_seen_at_once(web):  # noqa: F811
    client, svc, token, _ = web
    csrf = _login(client, svc, token)
    lib = svc.db.one("SELECT id FROM libraries")["id"]
    before = client.get(f"/api/old?library_id={lib}").json()
    plan = client.get("/api/plan").json()
    assert before["total"] == plan["count"] == 2

    r = client.post("/api/rules", headers={"x-csrf-token": csrf},
                    json={"library_id": lib, "path": "Archives", "kind": "never"})  # fmt: skip
    assert r.status_code == 200
    assert client.get(f"/api/old?library_id={lib}").json()["total"] == 1
    assert client.get("/api/plan").json()["count"] == 1

    # written outside the web interface, as a scheduled run or the command line would
    svc.db.execute("DELETE FROM items WHERE library_id=? AND is_folder=0", (lib,))
    assert client.get(f"/api/old?library_id={lib}").json()["total"] == 0
    root = client.get(f"/api/tree?library_id={lib}").json()["items"]
    assert all(i["bytes"] == 0 for i in root if i["folder"])


def test_the_date_filter_keeps_what_a_shorter_rule_takes(env: Env):
    """The inventory is pre-filtered on the shortest duration in force, not on the default."""
    env.archiver().run()  # synchronises
    lib_row = env.db.one("SELECT * FROM libraries")
    env.cfg.sites[0].libraries[0].retention = "50y"
    from sharecellar.service import Service

    lib = Service(env.cfg, db=env.db, audit=env.audit, graph_factory=lambda c: env.graph)._lib_from_db(lib_row)  # fmt: skip
    assert list(planner.iter_candidates(env.cfg, env.db, lib)) == []
    env.db.execute(
        "INSERT INTO rules(library_id,path,kind,value,created_at) VALUES (?,?,?,?,?)",
        (lib.id, "Archives", "retention", "1y", "2026-01-01"),
    )
    assert [c.path for c in planner.iter_candidates(env.cfg, env.db, lib)] == ["Archives/vieux.pdf"]


def test_journal_pages_go_back_in_time(tmp_path):
    log = AuditLog(tmp_path / "audit")
    for i in range(3000):  # bigger than one read block
        log.event("note", f"ligne {i} é")
    details = [r["detail"] for r in log.tail(2)]
    assert details == ["ligne 2999 é", "ligne 2998 é"]
    assert [r["detail"] for r in log.tail(2, offset=2)] == ["ligne 2997 é", "ligne 2996 é"]
    assert [r["detail"] for r in log.tail(5, offset=2998)] == ["ligne 1 é", "ligne 0 é"]
    assert len(log.tail(10_000)) == 3000
    assert [r["detail"] for r in log.tail(5, query="LIGNE 1500 ")] == ["ligne 1500 é"]
