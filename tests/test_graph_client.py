from __future__ import annotations

import httpx
import pytest

from sharecellar import USER_AGENT
from sharecellar.graph.api import (
    GraphError,
    GraphNotFound,
    GraphPreconditionFailed,
    ReadOnlyViolation,
)
from sharecellar.graph.client import GraphClient


def client(handler, **kw) -> tuple[GraphClient, list[float]]:
    sleeps: list[float] = []
    c = GraphClient("https://graph.test/v1.0", lambda: "TOKEN", transport=httpx.MockTransport(handler),
                    sleep=sleeps.append, **kw)  # fmt: skip
    return c, sleeps


def test_read_only_blocks_before_any_network_call():
    calls = []
    c, _ = client(lambda r: calls.append(r) or httpx.Response(200, json={}), read_only=True)
    for method in ("DELETE", "POST", "PUT", "PATCH"):
        with pytest.raises(ReadOnlyViolation):
            c.request(method, "/drives/x/items/y")
    with pytest.raises(ReadOnlyViolation):
        c.delete_item("d", "i", None, permanent=True)
    assert calls == []  # not a single request left the process


def test_headers_and_throttling_backoff():
    seen = []

    def handler(req: httpx.Request):
        seen.append(req)
        if len(seen) == 1:
            return httpx.Response(429, headers={"Retry-After": "7"})
        if len(seen) == 2:
            return httpx.Response(503)
        return httpx.Response(200, json={"id": "site-1", "displayName": "Compta", "webUrl": "w"})

    c, sleeps = client(handler)
    out = c.resolve_site("https://contoso.sharepoint.com/sites/Compta")
    assert out["id"] == "site-1"
    assert sleeps[0] == 7.0 and 0.5 <= sleeps[1] <= 2.0  # Retry-After honoured, then backoff
    assert seen[0].headers["user-agent"] == USER_AGENT and USER_AGENT.startswith("ISV|")
    assert seen[0].headers["authorization"] == "Bearer TOKEN"
    assert seen[0].url.path.endswith("/sites/contoso.sharepoint.com:/sites/Compta")


def test_gives_up_after_max_retries():
    c, sleeps = client(lambda r: httpx.Response(503), max_retries=2)
    with pytest.raises(GraphError) as ei:
        c.get_item("d", "i")
    assert ei.value.status == 503 and len(sleeps) == 2


def test_error_mapping():
    def handler(req):
        if req.method == "DELETE":
            return httpx.Response(
                412, json={"error": {"code": "preconditionFailed", "message": "etag"}}
            )
        return httpx.Response(404, json={"error": {"code": "itemNotFound", "message": "nope"}})

    c, _ = client(handler, read_only=False)
    assert c.get_item("d", "i") is None
    with pytest.raises(GraphPreconditionFailed):
        c.delete_item("d", "i", '"etag"', permanent=False)
    with pytest.raises(GraphNotFound):
        c.resolve_site("https://contoso.sharepoint.com/sites/x")


def test_delete_uses_if_match_and_permanent_endpoint():
    seen = []
    c, _ = client(lambda r: seen.append(r) or httpx.Response(204), read_only=False)
    c.delete_item("d", "i", '"v1"', permanent=True)
    c.delete_item("d", "i", '"v2"', permanent=False)
    assert seen[0].method == "POST" and seen[0].url.path.endswith("/items/i/permanentDelete")
    assert seen[1].method == "DELETE" and seen[1].headers["if-match"] == '"v2"'


def test_ranged_download_resumes_at_offset_without_bearer_on_cdn():
    data = bytes(range(256)) * 40  # 10240 bytes
    reqs = []

    def handler(req: httpx.Request):
        reqs.append(req)
        if req.url.host == "graph.test":
            return httpx.Response(
                200, json={"id": "i", "@microsoft.graph.downloadUrl": "https://cdn.test/f"}
            )
        a, b = req.headers["range"].removeprefix("bytes=").split("-")
        return httpx.Response(206, content=data[int(a) : int(b) + 1])

    c, _ = client(handler, download_chunk=4096)
    got = b"".join(c.read_range("d", "i", 1000, len(data)))
    assert got == data[1000:]
    cdn = [r for r in reqs if r.url.host == "cdn.test"]
    assert len(cdn) == 3 and all("authorization" not in r.headers for r in cdn)
    assert cdn[0].headers["range"] == "bytes=1000-5095"


def test_delta_pagination_and_link():
    pages = {
        "/v1.0/drives/d/root/delta": {
            "value": [{"id": 1}],
            "@odata.nextLink": "https://graph.test/v1.0/p2",
        },
        "/v1.0/p2": {
            "value": [{"id": 2}],
            "@odata.deltaLink": "https://graph.test/v1.0/delta?token=T",
        },
    }
    c, _ = client(lambda r: httpx.Response(200, json=pages[r.url.path]))
    out = list(c.delta_pages("d", None))
    assert [len(p) for p, _ in out] == [1, 1]
    assert out[0][1] is None and out[1][1].endswith("token=T")


def test_get_item_adds_the_checked_out_state_that_graph_only_returns_when_selected():
    calls = []

    def handler(r: httpx.Request) -> httpx.Response:
        calls.append(dict(r.url.params))
        if r.url.params.get("$select"):
            return httpx.Response(200, json={"id": "i", "publication": {"level": "checkout"}})
        return httpx.Response(200, json={"id": "i", "name": "a.docx", "file": {}})

    c, _ = client(handler)
    item = c.get_item("d", "i")
    assert item["publication"] == {"level": "checkout"} and item["name"] == "a.docx"
    assert calls == [{}, {"$select": "id,publication"}]


def test_get_item_does_not_ask_for_publication_on_folders():
    calls = []

    def handler(r: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json={"id": "f", "folder": {"childCount": 0}})

    c, _ = client(handler)
    assert c.get_item("d", "f")["id"] == "f" and len(calls) == 1
