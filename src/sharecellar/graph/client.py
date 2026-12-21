"""HTTP implementation of :class:`GraphAPI` on top of httpx.

* 429 / 502 / 503 / 504 and network errors are retried with ``Retry-After`` or exponential
  backoff (+ jitter).
* ``read_only=True`` (the default) makes *every* non-GET request raise ``ReadOnlyViolation``
  before anything leaves the machine — this is the guard behind ``dry-run``.
* Downloads use ranged requests against the pre-authenticated ``downloadUrl`` (no bearer token
  is ever sent to the CDN host) and can resume at any offset.
"""

from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

import httpx

from .. import USER_AGENT
from .api import (
    GraphError,
    GraphNotFound,
    GraphPreconditionFailed,
    GraphUnauthorized,
    ReadOnlyViolation,
)

log = logging.getLogger("sharecellar.graph")

RETRY_STATUS = {429, 500, 502, 503, 504}
SAFE_METHODS = {"GET", "HEAD"}
UPLOAD_CHUNK = 320 * 1024 * 32  # 10 MiB, a multiple of 320 KiB as Graph requires
SMALL_UPLOAD_MAX = 4 * 1024 * 1024


def _enc(name: str) -> str:
    return quote(name, safe="")


class GraphClient:
    def __init__(
        self,
        base_url: str,
        token_fn: Callable[[], str],
        *,
        read_only: bool = True,
        max_retries: int = 6,
        timeout: float = 120.0,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        download_chunk: int = 16 * 1024 * 1024,
    ):
        self.base = base_url.rstrip("/")
        self._token_fn = token_fn
        self.read_only = read_only
        self.max_retries = max_retries
        self._sleep = sleep
        self.download_chunk = download_chunk
        self._http = httpx.Client(
            timeout=httpx.Timeout(timeout, connect=30.0),
            transport=transport,
            headers={"User-Agent": USER_AGENT},
            follow_redirects=True,
        )

    # ------------------------------------------------------------- plumbing
    def close(self) -> None:
        self._http.close()

    def _url(self, path_or_url: str) -> str:
        return path_or_url if path_or_url.startswith("http") else f"{self.base}{path_or_url}"

    def request(
        self,
        method: str,
        path_or_url: str,
        *,
        json: Any = None,
        content: bytes | None = None,
        headers: dict[str, str] | None = None,
        params: dict[str, str] | None = None,
        authenticated: bool = True,
        stream: bool = False,
        ok: tuple[int, ...] = (),
    ) -> httpx.Response:
        method = method.upper()
        if method not in SAFE_METHODS and self.read_only:
            raise ReadOnlyViolation(f"{method} {urlparse(path_or_url).path} blocked: read-only")
        url = self._url(path_or_url)
        attempt = 0
        refreshed = False
        while True:
            hdrs = dict(headers or {})
            if authenticated:
                hdrs["Authorization"] = f"Bearer {self._token_fn()}"
            try:
                req = self._http.build_request(
                    method, url, json=json, content=content, headers=hdrs, params=params
                )
                resp = self._http.send(req, stream=stream)
            except (httpx.TransportError, httpx.TimeoutException) as exc:
                if attempt >= self.max_retries:
                    raise GraphError(0, "network", f"{type(exc).__name__}: {exc}") from exc
                self._backoff(attempt, None)
                attempt += 1
                continue
            if resp.status_code in ok or resp.status_code < 400:
                return resp
            if stream:
                resp.read()
            if resp.status_code == 401 and authenticated and not refreshed:
                refreshed = True  # token may have expired mid-run; msal re-fetches on next call
                resp.close()
                continue
            if resp.status_code in RETRY_STATUS and attempt < self.max_retries:
                retry_after = resp.headers.get("Retry-After")
                resp.close()
                self._backoff(attempt, retry_after)
                attempt += 1
                continue
            raise self._error(resp)

    def _backoff(self, attempt: int, retry_after: str | None) -> None:
        delay: float
        try:
            delay = float(retry_after) if retry_after else 0.0
        except ValueError:
            delay = 0.0
        if delay <= 0:
            delay = min(2.0**attempt, 120.0) * (0.5 + random.random() / 2)  # noqa: S311
        log.warning("throttled or transient error, retrying in %.1fs", delay)
        self._sleep(delay)

    @staticmethod
    def _error(resp: httpx.Response) -> GraphError:
        code, message = "", ""
        try:
            err = resp.json().get("error", {})
            code, message = str(err.get("code", "")), str(err.get("message", ""))
        except Exception:  # noqa: BLE001
            message = resp.text[:200]
        rid = resp.headers.get("request-id", "")
        cls = {401: GraphUnauthorized, 403: GraphUnauthorized, 404: GraphNotFound}.get(
            resp.status_code, GraphPreconditionFailed if resp.status_code == 412 else GraphError
        )
        return cls(resp.status_code, code, message[:300], rid)

    def _json(self, method: str, path: str, **kw: Any) -> dict[str, Any]:
        return self.request(method, path, **kw).json()

    # ---------------------------------------------------------------- reads
    def resolve_site(self, site_url: str) -> dict[str, Any]:
        u = urlparse(site_url)
        data = self._json("GET", f"/sites/{u.netloc}:{quote(u.path.rstrip('/'), safe='/')}")
        return {
            "id": data["id"],
            "name": data.get("displayName", ""),
            "web_url": data.get("webUrl"),
        }

    def list_drives(self, site_id: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        url: str | None = f"/sites/{site_id}/drives"
        while url:
            data = self._json("GET", url)
            out += [
                {
                    "id": d["id"],
                    "name": d["name"],
                    "web_url": d.get("webUrl"),
                    "type": d.get("driveType"),
                }
                for d in data.get("value", [])
            ]
            url = data.get("@odata.nextLink")
        return out

    def drive_quota(self, drive_id: str) -> dict[str, Any]:
        data = self._json("GET", f"/drives/{drive_id}", params={"$select": "id,quota"})
        return data.get("quota", {})

    def delta_pages(
        self, drive_id: str, delta_link: str | None
    ) -> Iterator[tuple[list[dict[str, Any]], str | None]]:
        url: str | None = delta_link or f"/drives/{drive_id}/root/delta"
        while url:
            data = self._json("GET", url)
            nxt = data.get("@odata.nextLink")
            yield data.get("value", []), (None if nxt else data.get("@odata.deltaLink"))
            url = nxt

    def get_item(self, drive_id: str, item_id: str) -> dict[str, Any] | None:
        """The item, including its checked-out state.

        Graph does not return the ``publication`` facet unless it is selected explicitly (verified
        on a real tenant: neither delta nor a plain GET carry it), and selecting it restricts the
        other fields, so it is read with a second, tiny request and merged in.
        """
        url = f"/drives/{drive_id}/items/{item_id}"
        try:
            item = self._json("GET", url)
            if "folder" not in item and "publication" not in item:
                pub = self._json("GET", url, params={"$select": "id,publication"}).get(
                    "publication"
                )
                if pub:
                    item["publication"] = pub
            return item
        except GraphNotFound:
            return None

    def read_range(self, drive_id: str, item_id: str, start: int, end: int) -> Iterator[bytes]:
        """Yield bytes [start, end) of the file, using several ranged requests."""
        pos = start
        item = self.get_item(drive_id, item_id)
        if item is None:
            raise GraphNotFound(404, "itemNotFound", "item vanished during download")
        dl_url = item.get("@microsoft.graph.downloadUrl")
        url_refreshes = 0
        while pos < end:
            stop = min(pos + self.download_chunk, end) - 1
            hdrs = {"Range": f"bytes={pos}-{stop}"}
            try:
                if dl_url:
                    resp = self.request(
                        "GET", dl_url, headers=hdrs, authenticated=False, stream=True
                    )
                else:
                    resp = self.request(
                        "GET",
                        f"/drives/{drive_id}/items/{item_id}/content",
                        headers=hdrs,
                        stream=True,
                    )
            except GraphUnauthorized:
                # pre-authenticated URL expired: ask for a fresh one and retry this range
                url_refreshes += 1
                if url_refreshes > 3:
                    raise
                item = self.get_item(drive_id, item_id)
                dl_url = (item or {}).get("@microsoft.graph.downloadUrl")
                continue
            try:
                if resp.status_code == 200 and pos > 0:
                    raise GraphError(200, "rangeIgnored", "server ignored the Range header")
                for block in resp.iter_bytes(1024 * 1024):
                    yield block
                    pos += len(block)
            finally:
                resp.close()

    def versions(self, drive_id: str, item_id: str) -> list[dict[str, Any]]:
        try:
            return self._json("GET", f"/drives/{drive_id}/items/{item_id}/versions").get(
                "value", []
            )
        except GraphError:
            return []

    def permissions(self, drive_id: str, item_id: str) -> list[dict[str, Any]]:
        try:
            return self._json("GET", f"/drives/{drive_id}/items/{item_id}/permissions").get(
                "value", []
            )
        except GraphError:
            return []

    def retention_label(self, drive_id: str, item_id: str) -> tuple[str, str | None]:
        """Return ("none"|"labeled"|"unknown", label name)."""
        try:
            data = self._json("GET", f"/drives/{drive_id}/items/{item_id}/retentionLabel")
        except GraphNotFound:
            return "none", None
        except GraphError as exc:
            log.info("retention label unreadable (%s)", exc.status)
            return "unknown", None
        name = data.get("name")
        return ("labeled", name) if name else ("none", None)

    # --------------------------------------------------------------- writes
    def delete_item(self, drive_id: str, item_id: str, etag: str | None, permanent: bool) -> None:
        headers = {"If-Match": etag} if etag else {}
        if permanent:
            self.request(
                "POST", f"/drives/{drive_id}/items/{item_id}/permanentDelete", headers=headers
            )
        else:
            self.request("DELETE", f"/drives/{drive_id}/items/{item_id}", headers=headers)

    def child_by_name(self, drive_id: str, parent_id: str, name: str) -> dict[str, Any] | None:
        try:
            return self._json("GET", f"/drives/{drive_id}/items/{parent_id}:/{_enc(name)}")
        except GraphNotFound:
            return None

    def create_folder(self, drive_id: str, parent_id: str, name: str) -> dict[str, Any]:
        return self._json(
            "POST",
            f"/drives/{drive_id}/items/{parent_id}/children",
            json={"name": name, "folder": {}, "@microsoft.graph.conflictBehavior": "fail"},
        )

    def checkout_item(self, drive_id: str, item_id: str) -> None:
        self.request("POST", f"/drives/{drive_id}/items/{item_id}/checkout")

    def set_file_times(
        self, drive_id: str, item_id: str, created: str | None, modified: str | None
    ) -> None:
        info = {
            k: v for k, v in (("createdDateTime", created), ("lastModifiedDateTime", modified)) if v
        }
        if info:
            self.request(
                "PATCH", f"/drives/{drive_id}/items/{item_id}", json={"fileSystemInfo": info}
            )

    def upload(
        self,
        drive_id: str,
        parent_id: str,
        name: str,
        source: Path | bytes,
        *,
        replace: bool = False,
    ) -> dict[str, Any]:
        behavior = "replace" if replace else "fail"
        size = len(source) if isinstance(source, bytes) else source.stat().st_size
        base = f"/drives/{drive_id}/items/{parent_id}:/{_enc(name)}:"
        if size <= SMALL_UPLOAD_MAX:
            data = source if isinstance(source, bytes) else source.read_bytes()
            return self._json(
                "PUT",
                f"{base}/content",
                content=data,
                params={"@microsoft.graph.conflictBehavior": behavior},
                headers={"Content-Type": "application/octet-stream"},
            )
        session = self._json(
            "POST",
            f"{base}/createUploadSession",
            json={"item": {"@microsoft.graph.conflictBehavior": behavior, "name": name}},
        )
        upload_url = session["uploadUrl"]
        assert not isinstance(source, bytes)
        result: dict[str, Any] = {}
        with open(source, "rb") as fh:
            pos = 0
            while pos < size:
                chunk = fh.read(UPLOAD_CHUNK)
                resp = self.request(
                    "PUT",
                    upload_url,
                    content=chunk,
                    authenticated=False,  # the upload URL is pre-authenticated
                    headers={"Content-Range": f"bytes {pos}-{pos + len(chunk) - 1}/{size}"},
                    ok=(200, 201, 202),
                )
                pos += len(chunk)
                if resp.status_code in (200, 201):
                    result = resp.json()
        return result
