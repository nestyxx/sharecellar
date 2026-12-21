"""Test-data generator for a *test* SharePoint site: varied sizes and (backdated) dates,
tricky names, deep paths, an empty file, a large file and a checked-out file.

Everything goes under one folder so it can be deleted in one click afterwards.
"""

from __future__ import annotations

import random
import tempfile
import unicodedata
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


def _content(spec: Spec) -> bytes:
    rnd = random.Random(spec.path)
    return rnd.randbytes(spec.size) if spec.size else b""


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
        raise PermissionError("testdata needs a writable client (write role on the test site)")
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
                    progress(f"could not check out {spec.path}: {exc}")
            done += 1
            progress(f"uploaded {spec.path} ({spec.size} B, {spec.age_years} years old)")
    return done
