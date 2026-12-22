"""Test-data generator for a *test* SharePoint site: varied sizes and (backdated) dates,
tricky names, deep paths, an empty file, a large file and a checked-out file.

Everything goes under one folder so it can be deleted in one click afterwards.
"""

from __future__ import annotations

import base64
import io
import random
import tempfile
import unicodedata
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from .graph.api import GraphAPI, GraphError
from .util import iso, utcnow

ROOT_FOLDER = "ShareCellar-Test-Data"


@dataclass(frozen=True)
class Spec:
    path: str  # relative to ROOT_FOLDER
    size: int
    age_years: float  # age of the last modification
    checkout: bool = False
    created_years: float | None = None  # age of the creation date (defaults to age_years)


def default_specs(big_mb: int = 0) -> list[Spec]:
    nfd = unicodedata.normalize("NFD", "résumé détaillé.txt")
    specs = [
        Spec("Contrats/Contrat 2019 – final (v2).docx", 180_000, 6.5),
        Spec("Contrats/Contrat récent.docx", 90_000, 0.3),
        Spec("Compta/2018/Facture n°42 & Fils.pdf", 420_000, 8.2),
        Spec("Compta/2020/Bilan 2020.xlsx", 1_200_000, 5.1),
        Spec("Compta/2023/Bilan 2023.xlsx", 1_300_000, 2.4),
        Spec("Compta/2025/Budget 2025.xlsx", 800_000, 0.4),
        Spec(f"Divers/{nfd}", 12_000, 7.0),
        Spec("Divers/100% sûr #1.txt", 5_000, 4.0),
        Spec("Divers/vide.txt", 0, 5.0),
        Spec("Divers/notes.one", 50_000, 9.0),
        Spec("Divers/" + "très long nom de fichier " * 7 + ".docx", 40_000, 6.0),
        Spec("/".join(f"niveau {i}" for i in range(1, 12)) + "/profond.pdf", 70_000, 5.5),
        Spec("Modèles/modèle.dotx", 30_000, 9.0),
        Spec("Divers/verrouillé.docx", 60_000, 6.0, checkout=True),
        Spec("Photos/image 1.jpg", 3_500_000, 3.5),
        Spec("Photos/image 2.jpg", 4_800_000, 1.2),
        # Created long ago but edited recently: must NOT be archived (age = last modification).
        Spec("Clients/ACME/Cahier des charges.docx", 210_000, 0.2, created_years=9.0),
        Spec("Clients/ACME/Devis 2019.pdf", 150_000, 6.2, created_years=6.4),
        Spec("Clients/ACME/Livraisons/2018/bon 001.pdf", 60_000, 7.5),
        Spec("Clients/ACME/Livraisons/2018/bon 002.pdf", 61_000, 7.5),
        Spec("Clients/ACME/Livraisons/2024/bon 101.pdf", 62_000, 1.4),
        Spec("Clients/Globex/Contrat cadre.docx", 330_000, 10.0, created_years=10.5),
        Spec("Clients/Globex/Avenant 1.docx", 45_000, 5.2),
        # A working folder full of old files: the one to pin ("never archive") in the UI tests.
        Spec("Projet en cours/plan.xlsx", 520_000, 6.0),
        Spec("Projet en cours/spec.docx", 140_000, 7.0),
        Spec("Projet en cours/archive/ancien.docx", 140_000, 8.0),
        # Same name in two different folders.
        Spec("Doublons/A/rapport.docx", 80_000, 6.0),
        Spec("Doublons/B/rapport.docx", 81_000, 6.0),
        Spec("RH/Fiche de paie 2019.pdf", 95_000, 6.9),
        Spec("RH/Fiche de paie 2020.pdf", 96_000, 5.9),
        Spec("RH/Fiche de paie 2024.pdf", 97_000, 1.9),
    ]
    if big_mb:
        specs.append(Spec("Gros/archive-volumineuse.bin", big_mb * 1024 * 1024, 6.0))
    return specs


_LOREM = (
    "ShareCellar test document. Ce fichier de test est factice mais valide : il s'ouvre normalement. "
    "Sed ut perspiciatis unde omnis iste natus error sit voluptatem accusantium doloremque laudantium. "
)
_JPEG_1X1 = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAMCAgMCAgMDAwMEAwMEBQgFBQQEBQoHBwYIDAoMDAsKCwsNDhIQDQ4R"
    "DgsLEBYQERMUFRUVDA8XGBYUGBIUFRT/2wBDAQMEBAUEBQkFBQkUDQsNFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQU"
    "FBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBT/wAARCAAQABADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAA"
    "AAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAk"
    "M2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKT"
    "lJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QA"
    "HwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdh"
    "cRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hp"
    "anN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk"
    "5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDwqiiiv1g/nQ//2Q=="
)
_CT = "http://schemas.openxmlformats.org/package/2006/content-types"
_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
_OD = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def _text(n: int, seed: str) -> str:
    """About n characters of harmless text (made unique per file so hashes differ)."""
    block = f"[{seed}] " + _LOREM
    return (block * (n // len(block) + 1))[: max(n, len(block))]


def _zip(parts: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return buf.getvalue()


def _docx(size: int, seed: str, template: bool = False) -> bytes:
    ct = "template.main" if template else "document.main"
    body = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in _wrap(_text(size, seed)))
    return _zip(
        {
            "[Content_Types].xml": f'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="{_CT}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{ct}+xml"/></Types>',
            "_rels/.rels": f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{_REL}"><Relationship Id="rId1" Type="{_OD}/officeDocument" Target="word/document.xml"/></Relationships>',
            "word/document.xml": f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>',
        }
    )


def _xlsx(size: int, seed: str) -> bytes:
    rows = "".join(
        f'<row r="{i + 1}"><c r="A{i + 1}" t="inlineStr"><is><t>{line}</t></is></c></row>'
        for i, line in enumerate(_wrap(_text(size, seed)))
    )
    return _zip(
        {
            "[Content_Types].xml": f'<?xml version="1.0" encoding="UTF-8"?><Types xmlns="{_CT}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
            "_rels/.rels": f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{_REL}"><Relationship Id="rId1" Type="{_OD}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
            "xl/workbook.xml": f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{_OD}"><sheets><sheet name="Feuil1" sheetId="1" r:id="rId1"/></sheets></workbook>',
            "xl/_rels/workbook.xml.rels": f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{_REL}"><Relationship Id="rId1" Type="{_OD}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
            "xl/worksheets/sheet1.xml": f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{rows}</sheetData></worksheet>',
        }
    )


def _wrap(text: str, width: int = 90) -> list[str]:
    return [
        text[i : i + width].replace("&", "et").replace("<", "(").replace(">", ")")
        for i in range(0, len(text), width)
    ]


def _pdf(size: int, seed: str) -> bytes:
    stream = (
        b"BT /F1 14 Tf 72 720 Td ("
        + f"ShareCellar test - {seed}".encode("latin-1", "replace")
        .replace(b"(", b"[")
        .replace(b")", b"]")
        + b") Tj ET"
    )
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o.replace(b"\\n", b"\n") + b"\nendobj\n"
    pad = max(0, size - len(out) - 400)
    if pad:
        out += (
            b"% " + (_text(pad, seed).encode("ascii", "ignore")[:pad]).replace(b"\n", b" ") + b"\n"
        )
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def _jpeg(size: int, seed: str) -> bytes:
    pad = max(0, size - len(_JPEG_1X1))
    com = b""
    rnd = random.Random(seed)
    while pad > 0:
        n = min(pad, 60000)
        com += b"\xff\xfe" + (n + 2).to_bytes(2, "big") + rnd.randbytes(n)
        pad -= n + 4
    return _JPEG_1X1[:2] + com + _JPEG_1X1[2:]


def _content(spec: Spec) -> bytes:
    """A real, openable file for the common formats (Word, Excel, PDF, text, JPEG); random bytes otherwise."""
    if not spec.size:
        return b""
    ext = spec.path.rsplit(".", 1)[-1].lower() if "." in spec.path else ""
    seed = spec.path
    if ext in ("docx", "dotx"):
        return _docx(spec.size, seed, template=ext == "dotx")
    if ext == "xlsx":
        return _xlsx(spec.size, seed)
    if ext == "pdf":
        return _pdf(spec.size, seed)
    if ext == "txt":
        return _text(spec.size, seed).encode("utf-8")
    if ext == "jpg":
        return _jpeg(spec.size, seed)
    return random.Random(spec.path).randbytes(spec.size)


def generate(
    graph: GraphAPI,
    drive_id: str,
    specs: list[Spec],
    *,
    progress: Callable[[str], None] = lambda m: None,
    checkout: Callable[[str, str], None] | None = None,
) -> int:
    """Upload ``specs`` under ROOT_FOLDER. Requires a writable client."""
    if getattr(graph, "read_only", True):
        raise PermissionError(
            "testdata demande un client en écriture (rôle « write » sur le site de test)"
        )
    root_item = (graph.get_item(drive_id, "root") or {})["id"]
    folders: dict[str, str] = {}

    def folder(parts: list[str]) -> str:
        parent, key = root_item, ""
        for p in parts:
            key += "/" + p
            if key not in folders:
                found = graph.child_by_name(drive_id, parent, p)
                folders[key] = (found or graph.create_folder(drive_id, parent, p))["id"]
            parent = folders[key]
        return parent

    now = utcnow()
    done = 0
    with tempfile.TemporaryDirectory() as tmp:
        for spec in specs:
            parts = [ROOT_FOLDER, *spec.path.split("/")]
            parent = folder(parts[:-1])
            if graph.child_by_name(drive_id, parent, parts[-1]):
                progress(f"exists, skipped: {spec.path}")
                continue
            tmp_file = Path(tmp) / "payload"
            tmp_file.write_bytes(_content(spec))
            item = graph.upload(drive_id, parent, parts[-1], tmp_file)
            modified = iso(now - timedelta(days=365.25 * spec.age_years))
            created = iso(now - timedelta(days=365.25 * (spec.created_years or spec.age_years)))
            graph.set_file_times(drive_id, item["id"], created, modified)
            if spec.checkout and checkout:
                try:
                    checkout(drive_id, item["id"])
                except GraphError as exc:
                    progress(f"extraction impossible de {spec.path} : {exc}")
            done += 1
            progress(f"uploaded {spec.path} ({spec.size} B, {spec.age_years} years old)")
    return done
