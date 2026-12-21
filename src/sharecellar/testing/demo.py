"""Self-contained demo: a fake SharePoint site + the real engine and web UI."""

from __future__ import annotations

import random
import secrets
from pathlib import Path

from ..config import AppConfig
from ..service import Service
from ..util import iso, utcnow
from ..web.security import hash_password
from .fakegraph import FakeGraph, years_ago

DEMO_SITE = "https://demo.sharepoint.example/sites/Compta"


def build_demo(base: Path, *, mode: str = "live") -> tuple[Service, str]:
    base.mkdir(parents=True, exist_ok=True)
    cfg = AppConfig.model_validate({
        "tenant_id": "demo", "client_id": "demo",
        "auth": {"type": "secret", "client_secret_env": "UNUSED"},
        "data_dir": str(base / "data"),
        "destination": {"root": str(base / "archive"), "unc_prefix": r"\\NAS\Archives"},
        "defaults": {"mode": mode, "retention": "3y", "schedule": "0 2 * * *"},
        "safety": {"kill_switch_file": str(base / "data" / "STOP"), "allow_deletions": True,
                   "deletion_method": "permanent"},  # fmt: skip
        "sites": [{"url": DEMO_SITE, "libraries": [{"name": "Documents", "exclude": ["*.one"]}]}],
        "web": {"allowed_networks": ["127.0.0.0/8", "::1/128"]},
    })  # fmt: skip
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
    graph.add_file(drive, "Clients/Dupont SA/notes.one", b"x" * 5000, modified=years_ago(9))
    graph.add_file(drive, "Comptabilité/2018/Bilan 2018 (verrouillé).xlsx", b"y" * 90_000, modified=years_ago(8))  # fmt: skip
    graph.checkout(drive, "Comptabilité/2018/Bilan 2018 (verrouillé).xlsx")

    svc = Service(cfg, graph_factory=lambda c: graph)
    svc.sync_only()
    password = secrets.token_urlsafe(12)
    svc.db.execute("INSERT OR REPLACE INTO users(username, pw_hash, role, created_at) VALUES (?,?,?,?)",
                   ("demo", hash_password(password), "admin", iso(utcnow())))  # fmt: skip
    svc.start_background()
    return svc, password
