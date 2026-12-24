"""Self-contained demo: a fake SharePoint site + the real engine and web UI."""

from __future__ import annotations

import random
import secrets
from pathlib import Path

import yaml

from ..config import AppConfig
from ..service import Service
from ..util import iso, utcnow
from ..web.security import hash_password
from .fakegraph import FakeGraph, years_ago

DEMO_SITE = "https://demo.sharepoint.example/sites/Compta"
DEMO_SITE2 = "https://demo.sharepoint.example/sites/Direction"


def build_demo(base: Path, *, mode: str = "live") -> tuple[Service, str]:
    base.mkdir(parents=True, exist_ok=True)
    raw = {
        "tenant_id": "demo",
        "client_id": "demo",
        "auth": {"type": "secret", "client_secret_env": "UNUSED"},
        "data_dir": str(base / "data"),
        "destination": {"root": str(base / "archive"), "unc_prefix": r"\\NAS\Archives"},
        "defaults": {"mode": mode, "retention": "3y", "schedule": "0 2 * * *"},
        "safety": {
            "kill_switch_file": str(base / "data" / "STOP"),
            "allow_deletions": True,
            "deletion_method": "permanent",
        },  # fmt: skip
        "sites": [
            {
                "url": DEMO_SITE,
                "label": "Comptabilité",
                "retention": "3y",
                "libraries": [{"name": "Documents", "exclude": ["*.one"]}],
            },  # fmt: skip
            {
                "url": DEMO_SITE2,
                "label": "Direction",
                "retention": "5y",
                "libraries": [{"name": "Documents"}, {"name": "Contrats", "retention": "10y"}],
            },  # fmt: skip
        ],
        "web": {"allowed_networks": ["127.0.0.0/8", "::1/128"]},
    }
    cfg_path = base / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(raw, allow_unicode=True), encoding="utf-8")
    cfg = AppConfig.model_validate(raw)
    graph = FakeGraph(read_only=not cfg.deletions_allowed, page_size=50)
    drive = graph.add_site(DEMO_SITE, "Compta (demo)", ["Documents"])["Documents"]
    rnd = random.Random(42)
    layout = {
        "Clients": ["Dupont SA", "Martin & Fils", "Mairie d Exemple"],
        "Comptabilité": ["2018", "2019", "2020", "2021", "2022", "2023", "2024", "2025"],
        "RH": ["Contrats", "Fiches de paie"],
        "Projets": ["Alpha", "Beta"],
    }
    for top, subs in layout.items():
        for sub in subs:
            for i in range(rnd.randint(3, 7)):
                age = rnd.choice([0.1, 0.5, 1, 2, 3.5, 4, 6, 8])
                if sub.isdigit():
                    age = max(age, 2025 - int(sub) + 0.2) if int(sub) < 2024 else 0.3
                ext = rnd.choice(["pdf", "docx", "xlsx", "pptx"])
                size = rnd.choice([40_000, 120_000, 800_000, 2_500_000])
                graph.add_file(drive, f"{top}/{sub}/Document {i + 1}.{ext}",
                               rnd.randbytes(size), modified=years_ago(age))  # fmt: skip
    d2 = graph.add_site(DEMO_SITE2, "Direction (demo)", ["Documents", "Contrats"])
    for i in range(6):
        graph.add_file(
            d2["Documents"],
            f"Conseil/PV {2019 + i}.docx",
            rnd.randbytes(60_000),
            modified=years_ago(6 - i),
        )
        graph.add_file(
            d2["Contrats"],
            f"Fournisseurs/Contrat {i + 1}.pdf",
            rnd.randbytes(90_000),
            modified=years_ago(11 - i * 2),
        )
    graph.add_file(drive, "Clients/Dupont SA/notes.one", b"x" * 5000, modified=years_ago(9))
    graph.add_file(drive, "Comptabilité/2018/Bilan 2018 (verrouillé).xlsx", b"y" * 90_000, modified=years_ago(8))  # fmt: skip
    graph.checkout(drive, "Comptabilité/2018/Bilan 2018 (verrouillé).xlsx")

    def connect(c: AppConfig) -> FakeGraph:
        graph.read_only = not c.deletions_allowed  # like the real client: follows the mode
        return graph

    svc = Service(cfg, graph_factory=connect, config_path=cfg_path)
    svc.sync_only()
    password = secrets.token_urlsafe(12)
    svc.db.execute("INSERT OR REPLACE INTO users(username, pw_hash, role, created_at) VALUES (?,?,?,?)",
                   ("demo", hash_password(password), "admin", iso(utcnow())))  # fmt: skip
    svc.start_background()
    return svc, password
