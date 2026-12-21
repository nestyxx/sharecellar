"""The surface of Microsoft Graph that the engine depends on.

``GraphClient`` (real HTTP) and ``testing.fakegraph.FakeGraph`` (in-memory) both implement it,
so the whole archiving pipeline can be exercised without any tenant.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any, Protocol


class GraphError(Exception):
    def __init__(self, status: int, code: str = "", message: str = "", request_id: str = ""):
        self.status = status
        self.code = code
        self.message = message
        self.request_id = request_id
        super().__init__(f"Graph {status} {code}: {message}".strip())


class GraphNotFound(GraphError):
    pass


class GraphUnauthorized(GraphError):
    pass


class GraphPreconditionFailed(GraphError):
    """HTTP 412 — the item changed since we looked at it (ETag mismatch)."""


class ReadOnlyViolation(RuntimeError):
    """A write was attempted while the client is in read-only mode."""


class GraphAPI(Protocol):
    read_only: bool

    def resolve_site(self, site_url: str) -> dict[str, Any]: ...
    def list_drives(self, site_id: str) -> list[dict[str, Any]]: ...
    def drive_quota(self, drive_id: str) -> dict[str, Any]: ...
    def delta_pages(
        self, drive_id: str, delta_link: str | None
    ) -> Iterator[tuple[list[dict[str, Any]], str | None]]: ...
    def get_item(self, drive_id: str, item_id: str) -> dict[str, Any] | None: ...
    def read_range(self, drive_id: str, item_id: str, start: int, end: int) -> Iterator[bytes]: ...
    def versions(self, drive_id: str, item_id: str) -> list[dict[str, Any]]: ...
    def permissions(self, drive_id: str, item_id: str) -> list[dict[str, Any]]: ...
    def retention_label(self, drive_id: str, item_id: str) -> tuple[str, str | None]: ...
    def delete_item(
        self, drive_id: str, item_id: str, etag: str | None, permanent: bool
    ) -> None: ...
    def upload(
        self,
        drive_id: str,
        parent_id: str,
        name: str,
        source: Path | bytes,
        *,
        replace: bool = False,
    ) -> dict[str, Any]: ...
    def create_folder(self, drive_id: str, parent_id: str, name: str) -> dict[str, Any]: ...
    def child_by_name(self, drive_id: str, parent_id: str, name: str) -> dict[str, Any] | None: ...
    def checkout_item(self, drive_id: str, item_id: str) -> None: ...
    def set_file_times(
        self, drive_id: str, item_id: str, created: str | None, modified: str | None
    ) -> None: ...
