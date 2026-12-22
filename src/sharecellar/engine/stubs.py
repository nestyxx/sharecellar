"""Shortcut ("stub") files left in SharePoint where an archived file used to be."""

from __future__ import annotations

from urllib.parse import quote

from ..config import AppConfig

MARKER_SECTION = "ShareCellar"


def stub_name(cfg: AppConfig, original_name: str) -> str:
    suffix = cfg.stub.suffix
    if cfg.stub.type == "txt" and suffix.lower().endswith(".url"):
        suffix = suffix[:-4] + ".txt"
    return original_name + suffix


def unc_path(cfg: AppConfig, rel_parts: list[str]) -> str:
    base = cfg.destination.unc_prefix.rstrip("\\/")
    return base + "\\" + "\\".join(rel_parts)


def file_url(unc: str) -> str:
    """\\\\NAS\\Share\\a b\\c.pdf -> file://NAS/Share/a%20b/c.pdf (what Windows resolves)."""
    parts = [p for p in unc.replace("\\", "/").split("/") if p]
    return "file://" + "/".join(quote(p, safe="") for p in parts)


def build_stub(
    cfg: AppConfig,
    *,
    rel_parts: list[str],
    catalog_id: int,
    item_id: str,
    quickxor: str | None,
) -> bytes:
    unc = unc_path(cfg, rel_parts)
    if cfg.stub.type == "url":
        text = (
            "[InternetShortcut]\r\n"
            f"URL={file_url(unc)}\r\n"
            f"[{MARKER_SECTION}]\r\n"
            f"CatalogId={catalog_id}\r\n"
            f"OriginalItemId={item_id}\r\n"
            f"QuickXorHash={quickxor or ''}\r\n"
        )
    else:
        text = (
            "Ce fichier a été archivé par ShareCellar.\r\n"
            f"Emplacement sur le NAS : {unc}\r\n"
            f"Référence : {catalog_id} / {item_id}\r\n"
        )
    return text.encode("utf-8")
