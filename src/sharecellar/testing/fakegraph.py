"""In-memory Microsoft Graph double used by the test-suite and by ``sharecellar demo``.

It implements :class:`sharecellar.graph.api.GraphAPI` with the behaviours that matter for
archiving: delta tokens (incl. deletions), ETags that change on every edit, ranged reads,
conditional deletes, checked-out files, retention labels, quotas.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from ..graph.api import GraphError, GraphNotFound, GraphPreconditionFailed, ReadOnlyViolation
from ..quickxorhash import quickxor_b64
from ..util import iso, parse_iso, utcnow


class _Node:
    def __init__(self, id: str, name: str, parent: str | None, folder: bool):
        self.id, self.name, self.parent, self.folder = id, name, parent, folder
        self.content = b""
        self.created = self.modified = iso(utcnow())
        self.version = 1
        self.checked_out = False
        self.label: str | None = None
        self.label_unreadable = False
        self.root = False
        self.permissions: list[dict[str, Any]] = []
        self.versions: list[dict[str, Any]] = []

    @property
    def etag(self) -> str:
        return f'"{{{self.id}}},{self.version}"'


class FakeGraph:
    def __init__(self, *, read_only: bool = False, page_size: int = 3):
        self.read_only = read_only
        self.page_size = page_size
        self.sites: dict[str, dict[str, Any]] = {}
        self.drives: dict[str, dict[str, Any]] = {}
        self._ids = itertools.count(1)
        self._ver = 0
        self.nodes: dict[str, dict[str, _Node]] = {}  # drive_id -> id -> node
        self.changes: dict[str, list[tuple[int, str, bool]]] = {}  # drive -> (ver, id, deleted)
        self.calls: list[tuple[str, tuple]] = []  # every API call, for assertions
        self.writes: list[tuple[str, tuple]] = []
        self.hooks: dict[str, Callable[..., None]] = {}  # name -> fn(*args), may raise
        self.delta_expired = False

    # ------------------------------------------------------------ test builders
    def add_site(self, url: str, name: str, libraries: list[str]) -> dict[str, str]:
        sid = f"site-{next(self._ids)}"
        self.sites[url.rstrip("/").lower()] = {"id": sid, "name": name, "webUrl": url}
        out = {}
        for lib in libraries:
            did = f"drive-{next(self._ids)}"
            self.drives[did] = {"id": did, "name": lib, "site": sid, "webUrl": f"{url}/{lib}"}
            root = _Node(f"root-{did}", "root", None, True)
            root.root = True
            self.nodes[did] = {root.id: root}
            self.changes[did] = []
            self._touch(did, root)
            out[lib] = did
        return out

    def root_id(self, drive_id: str) -> str:
        return f"root-{drive_id}"

    def _find(self, drive_id: str, path: str, create_folders: bool = False) -> _Node:
        node = self.nodes[drive_id][self.root_id(drive_id)]
        for part in [p for p in path.split("/") if p]:
            nxt = next((n for n in self.nodes[drive_id].values()
                        if n.parent == node.id and n.name.lower() == part.lower()), None)  # fmt: skip
            if nxt is None:
                if not create_folders:
                    raise KeyError(path)
                nxt = self._new(drive_id, node.id, part, True)
            node = nxt
        return node

    def _new(self, drive_id: str, parent: str, name: str, folder: bool) -> _Node:
        n = _Node(f"it-{next(self._ids)}", name, parent, folder)
        self.nodes[drive_id][n.id] = n
        self._touch(drive_id, n)
        return n

    def _touch(self, drive_id: str, n: _Node, deleted: bool = False) -> None:
        self._ver += 1
        self.changes[drive_id].append((self._ver, n.id, deleted))

    def add_file(
        self, drive_id: str, path: str, content: bytes, *, modified: datetime | str | None = None
    ) -> str:
        parent_path, _, name = path.rpartition("/")
        parent = self._find(drive_id, parent_path, create_folders=True)
        n = self._new(drive_id, parent.id, name, False)
        n.content = content
        if modified:
            n.modified = n.created = modified if isinstance(modified, str) else iso(modified)
        self._touch(drive_id, n)
        return n.id

    def modify_file(self, drive_id: str, path: str, content: bytes) -> None:
        n = self._find(drive_id, path)
        n.content, n.version, n.modified = content, n.version + 1, iso(utcnow())
        self._touch(drive_id, n)

    def node(self, drive_id: str, path: str) -> _Node:
        return self._find(drive_id, path)

    def exists(self, drive_id: str, path: str) -> bool:
        try:
            self._find(drive_id, path)
            return True
        except KeyError:
            return False

    def checkout(self, drive_id: str, path: str, on: bool = True) -> None:
        n = self._find(drive_id, path)
        n.checked_out = on
        n.version += 1
        self._touch(drive_id, n)

    def used_bytes(self, drive_id: str) -> int:
        return sum(len(n.content) for n in self.nodes[drive_id].values() if not n.folder)

    # ----------------------------------------------------------------- plumbing
    def _call(self, name: str, *args: Any) -> None:
        self.calls.append((name, args))
        if name in self.hooks:
            self.hooks[name](*args)

    def _write(self, name: str, *args: Any) -> None:
        if self.read_only:
            raise ReadOnlyViolation(f"{name} blocked: read-only")
        self.writes.append((name, args))
        self._call(name, *args)

    def _json(self, drive_id: str, n: _Node) -> dict[str, Any]:
        d: dict[str, Any] = {
            "id": n.id,
            "name": n.name,
            "size": len(n.content),
            "eTag": n.etag,
            "createdDateTime": n.created,
            "lastModifiedDateTime": n.modified,
            "webUrl": f"https://fake.sharepoint.example/{drive_id}/{n.id}",
            "createdBy": {"user": {"displayName": "Alice Example"}},
            "lastModifiedBy": {"user": {"displayName": "Bob Example"}},
            "parentReference": {"id": n.parent, "driveId": drive_id},
        }
        if n.root:
            d["root"] = {}
            d.pop("parentReference")
        if n.folder:
            d["folder"] = {"childCount": sum(1 for x in self.nodes[drive_id].values() if x.parent == n.id)}  # fmt: skip
        else:
            d["file"] = {"hashes": {"quickXorHash": quickxor_b64(n.content)}}
            d["@microsoft.graph.downloadUrl"] = f"https://download.fake.example/{n.id}"
        if n.checked_out:
            d["publication"] = {"level": "checkout"}
        return d

    # --------------------------------------------------------------- GraphAPI
    def resolve_site(self, site_url: str) -> dict[str, Any]:
        self._call("resolve_site", site_url)
        s = self.sites.get(site_url.rstrip("/").lower())
        if not s:
            raise GraphNotFound(404, "itemNotFound", f"site {urlparse(site_url).path} not found")
        return {"id": s["id"], "name": s["name"], "web_url": s["webUrl"]}

    def list_drives(self, site_id: str) -> list[dict[str, Any]]:
        self._call("list_drives", site_id)
        return [
            {"id": d["id"], "name": d["name"], "web_url": d["webUrl"], "type": "documentLibrary"}
            for d in self.drives.values()
            if d["site"] == site_id
        ]

    def drive_quota(self, drive_id: str) -> dict[str, Any]:
        used = self.used_bytes(drive_id)
        total = 1024**4
        return {"total": total, "used": used, "remaining": total - used, "state": "normal"}

    def delta_pages(
        self, drive_id: str, delta_link: str | None
    ) -> Iterator[tuple[list[dict[str, Any]], str | None]]:
        self._call("delta", drive_id, delta_link)
        if delta_link and self.delta_expired:
            raise GraphError(410, "resyncRequired", "delta token expired")
        since = int(delta_link.split(":")[1]) if delta_link else 0
        latest: dict[str, tuple[int, bool]] = {}
        for ver, iid, deleted in self.changes[drive_id]:
            if ver > since:
                latest[iid] = (ver, deleted)
        entries: list[dict[str, Any]] = []
        for iid, (_, deleted) in sorted(latest.items(), key=lambda kv: kv[1][0]):
            n = self.nodes[drive_id].get(iid)
            if deleted or n is None:
                entries.append({"id": iid, "deleted": {}})
            else:
                entry = self._json(drive_id, n)
                # Like the real service: delta does NOT report 'publication' (checked-out state);
                # only a direct GET of the item does.
                entry.pop("publication", None)
                entries.append(entry)
        link = f"fake-delta:{self._ver}"
        if not entries:
            yield [], link
            return
        for i in range(0, len(entries), self.page_size):
            page = entries[i : i + self.page_size]
            last = i + self.page_size >= len(entries)
            yield page, (link if last else None)

    def get_item(self, drive_id: str, item_id: str) -> dict[str, Any] | None:
        self._call("get_item", drive_id, item_id)
        if item_id == "root":
            item_id = self.root_id(drive_id)
        n = self.nodes[drive_id].get(item_id)
        return self._json(drive_id, n) if n else None

    def read_range(self, drive_id: str, item_id: str, start: int, end: int) -> Iterator[bytes]:
        self._call("read_range", drive_id, item_id, start, end)
        n = self.nodes[drive_id].get(item_id)
        if n is None:
            raise GraphNotFound(404, "itemNotFound", "gone")
        pos = start
        step = 1024  # small blocks so tests can interrupt mid-stream
        while pos < end:
            nxt = min(pos + step, end)
            if "read_block" in self.hooks:
                self.hooks["read_block"](pos)
            yield n.content[pos:nxt]
            pos = nxt

    def versions(self, drive_id: str, item_id: str) -> list[dict[str, Any]]:
        n = self.nodes[drive_id].get(item_id)
        return list(n.versions) if n else []

    def permissions(self, drive_id: str, item_id: str) -> list[dict[str, Any]]:
        n = self.nodes[drive_id].get(item_id)
        return list(n.permissions) if n else []

    def retention_label(self, drive_id: str, item_id: str) -> tuple[str, str | None]:
        n = self.nodes[drive_id].get(item_id)
        if n is None:
            return "none", None
        if n.label_unreadable:
            return "unknown", None
        return ("labeled", n.label) if n.label else ("none", None)

    def delete_item(self, drive_id: str, item_id: str, etag: str | None, permanent: bool) -> None:
        self._write("delete_item", drive_id, item_id, etag, permanent)
        n = self.nodes[drive_id].get(item_id)
        if n is None:
            raise GraphNotFound(404, "itemNotFound", "gone")
        if etag and etag != n.etag:
            raise GraphPreconditionFailed(412, "preconditionFailed", "etag mismatch")
        del self.nodes[drive_id][item_id]
        self._touch(drive_id, n, deleted=True)

    def child_by_name(self, drive_id: str, parent_id: str, name: str) -> dict[str, Any] | None:
        self._call("child_by_name", drive_id, parent_id, name)
        if parent_id == "root":
            parent_id = self.root_id(drive_id)
        for n in self.nodes[drive_id].values():
            if n.parent == parent_id and n.name.lower() == name.lower():
                return self._json(drive_id, n)
        return None

    def create_folder(self, drive_id: str, parent_id: str, name: str) -> dict[str, Any]:
        self._write("create_folder", drive_id, parent_id, name)
        return self._json(drive_id, self._new(drive_id, parent_id, name, True))

    def upload(
        self,
        drive_id: str,
        parent_id: str,
        name: str,
        source: Path | bytes,
        *,
        replace: bool = False,
    ) -> dict[str, Any]:
        self._write("upload", drive_id, parent_id, name)
        data = source if isinstance(source, bytes) else Path(source).read_bytes()
        existing = self.child_by_name(drive_id, parent_id, name)
        if existing and not replace:
            raise GraphError(409, "nameAlreadyExists", name)
        if existing:
            n = self.nodes[drive_id][existing["id"]]
            n.content, n.version, n.modified = data, n.version + 1, iso(utcnow())
            self._touch(drive_id, n)
        else:
            n = self._new(drive_id, parent_id, name, False)
            n.content = data
            self._touch(drive_id, n)
        return self._json(drive_id, n)

    def checkout_item(self, drive_id: str, item_id: str) -> None:
        self._write("checkout_item", drive_id, item_id)
        n = self.nodes[drive_id][item_id]
        n.checked_out = True
        n.version += 1
        self._touch(drive_id, n)

    def set_file_times(
        self, drive_id: str, item_id: str, created: str | None, modified: str | None
    ) -> None:
        self._write("set_file_times", drive_id, item_id)
        n = self.nodes[drive_id][item_id]
        if created:
            n.created = created
        if modified:
            n.modified = modified
        self._touch(drive_id, n)


def years_ago(years: float) -> str:
    return iso(utcnow() - __import__("datetime").timedelta(days=365.25 * years)) or ""


__all__ = ["FakeGraph", "years_ago", "parse_iso"]
