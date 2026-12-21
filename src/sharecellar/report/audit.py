"""Read-only audit: how much could be archived? CSV files + one self-contained HTML report."""

from __future__ import annotations

import csv
import html
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from ..config import AppConfig
from ..db import Database
from ..engine.inventory import Library
from ..graph.api import GraphAPI
from ..util import Retention, human_size, iso, parse_iso, sanitize_segment, utcnow

BUCKETS = [("plus de 1 an", 1), ("plus de 2 ans", 2), ("plus de 3 ans", 3),
           ("plus de 5 ans", 5)]  # fmt: skip
PRICE_PER_GB_MONTH = 0.20  # Microsoft extra storage list price (USD), for the estimate only


def compute(
    cfg: AppConfig,
    db: Database,
    libs: list[Library],
    *,
    graph: GraphAPI | None = None,
    probe_labels: int = 0,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or utcnow()
    cutoffs = [(label, years, Retention(years=years).cutoff(now)) for label, years in BUCKETS]
    data: dict[str, Any] = {"generated": iso(now), "libraries": [], "buckets": [], "folders": [],
                            "large": [], "problems": [], "totals": {}, "labels": None}  # fmt: skip
    totals = {"files": 0, "bytes": 0}
    bucket_tot = {label: [0, 0] for label, _, _ in cutoffs}
    folder_bytes: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    large: list[tuple[int, str, str, str]] = []
    probe_pool: list[tuple[Library, str, str]] = []
    max_path = cfg.destination.max_path_length

    for lib in libs:
        lrow = db.one("SELECT * FROM libraries WHERE id=?", (lib.id,))
        per_bucket = {label: [0, 0] for label, _, _ in cutoffs}
        n_files = n_bytes = 0
        for r in db.query(
            "SELECT * FROM items WHERE library_id=? AND is_folder=0 AND is_root=0", (lib.id,)
        ):
            size, path = int(r["size"] or 0), r["path"]
            n_files += 1
            n_bytes += size
            m = parse_iso(r["modified"])
            if r["checked_out"]:
                data["problems"].append((lib.name, path, "checked out", size))
            if r["is_stub"]:
                data["problems"].append((lib.name, path, "existing ShareCellar shortcut", size))
            if len(path) > max_path:
                data["problems"].append(
                    (lib.name, path, f"chemin de plus de {max_path} caractères", size)
                )
            if any(sanitize_segment(seg) != seg for seg in path.split("/")):
                data["problems"].append((lib.name, path, "nom à adapter sur le NAS", size))
            if m is None:
                continue
            old = False
            for label, _, cut in cutoffs:
                if m < cut:
                    per_bucket[label][0] += 1
                    per_bucket[label][1] += size
                    bucket_tot[label][0] += 1
                    bucket_tot[label][1] += size
                    old = True
            if old:
                top = "/".join(path.split("/")[:2]) if "/" in path else "(racine)"
                folder_bytes[(lib.name, top)][0] += 1
                folder_bytes[(lib.name, top)][1] += size
                large.append((size, lib.name, path, r["modified"]))
                if len(probe_pool) < probe_labels:
                    probe_pool.append((lib, r["item_id"], path))
        totals["files"] += n_files
        totals["bytes"] += n_bytes
        data["libraries"].append({
            "site": lib.site_url, "library": lib.name, "files": n_files, "bytes": n_bytes,
            "quota_used": lrow["quota_used"], "quota_total": lrow["quota_total"],
            "buckets": per_bucket,
        })  # fmt: skip
    data["totals"] = totals
    data["buckets"] = [
        {"label": label, "files": bucket_tot[label][0], "bytes": bucket_tot[label][1],
         "monthly_saving_usd": round(bucket_tot[label][1] / 1024**3 * PRICE_PER_GB_MONTH, 2)}
        for label, _, _ in cutoffs
    ]  # fmt: skip
    data["folders"] = [
        {"library": k[0], "folder": k[1], "files": v[0], "bytes": v[1]}
        for k, v in sorted(folder_bytes.items(), key=lambda kv: -kv[1][1])[:30]
    ]
    data["large"] = [
        {"library": lb, "path": p, "bytes": s, "modified": m}
        for s, lb, p, m in sorted(large, reverse=True)[:50]
    ]
    data["problems"] = [
        {"library": lb, "path": p, "issue": i, "bytes": s}
        for lb, p, i, s in data["problems"][:2000]
    ]
    if graph is not None and probe_pool:
        counts = {"none": 0, "labeled": 0, "unknown": 0}
        for lib, item_id, _ in probe_pool:
            state, _ = graph.retention_label(lib.drive_id, item_id)
            counts[state] += 1
        data["labels"] = {"sampled": len(probe_pool), **counts}
    return data


def write_reports(data: dict[str, Any], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.fromisoformat(data["generated"].replace("Z", "+00:00")).strftime(
        "%Y%m%d-%H%M%S"
    )
    paths: list[Path] = []

    def csv_file(name: str, header: list[str], rows: list[list[Any]]) -> None:
        p = out_dir / f"audit-{stamp}-{name}.csv"
        with open(p, "w", newline="", encoding="utf-8-sig") as fh:  # BOM: opens cleanly in Excel
            w = csv.writer(fh, delimiter=";")
            w.writerow(header)
            w.writerows(rows)
        paths.append(p)

    rows = []
    for lib in data["libraries"]:
        for label, (n, b) in lib["buckets"].items():
            rows.append([lib["site"], lib["library"], label, n, b, round(b / 1024**3, 3)])
    csv_file("synthese", ["site", "bibliothèque", "tranche", "fichiers", "octets", "Gio"], rows)
    csv_file("dossiers", ["bibliothèque", "dossier", "fichiers", "octets"],
             [[f["library"], f["folder"], f["files"], f["bytes"]] for f in data["folders"]])  # fmt: skip
    csv_file("gros-fichiers", ["bibliothèque", "chemin", "octets", "modifié"],
             [[f["library"], f["path"], f["bytes"], f["modified"]] for f in data["large"]])  # fmt: skip
    csv_file("problemes", ["bibliothèque", "chemin", "problème", "octets"],
             [[p["library"], p["path"], p["issue"], p["bytes"]] for p in data["problems"]])  # fmt: skip
    html_path = out_dir / f"audit-{stamp}.html"
    html_path.write_text(render_html(data), encoding="utf-8")
    paths.append(html_path)
    return paths


def render_html(d: dict[str, Any]) -> str:
    e = html.escape

    def table(head: list[str], rows: list[list[str]]) -> str:
        th = "".join(f"<th>{e(h)}</th>" for h in head)
        body = "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in r) + "</tr>" for r in rows)
        return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"

    buckets = table(
        ["Ancienneté", "Fichiers", "Volume", "Économie estimée / mois*"],
        [[b["label"], b["files"], human_size(b["bytes"]), f"${b['monthly_saving_usd']:.2f}"]
         for b in d["buckets"]],
    )  # fmt: skip
    libs = table(
        ["Site", "Bibliothèque", "Fichiers", "Volume"],
        [[lb["site"].rsplit("/", 1)[-1], lb["library"], lb["files"], human_size(lb["bytes"])]
         for lb in d["libraries"]],
    )  # fmt: skip
    folders = table(
        ["Bibliothèque", "Dossier", "Anciens fichiers", "Volume"],
        [[f["library"], f["folder"], f["files"], human_size(f["bytes"])] for f in d["folders"][:20]],
    )  # fmt: skip
    large = table(
        ["Bibliothèque", "Chemin", "Taille", "Dernière modification"],
        [[f["library"], f["path"], human_size(f["bytes"]), (f["modified"] or "")[:10]]
         for f in d["large"][:20]],
    )  # fmt: skip
    probs: dict[str, int] = defaultdict(int)
    for p in d["problems"]:
        probs[p["issue"]] += 1
    problems = table(["Problème", "Fichiers"], [[k, v] for k, v in probs.items()]) if probs else "<p>Aucun trouvé.</p>"  # fmt: skip
    labels = ""
    if d.get("labels"):
        lb = d["labels"]
        labels = (f"<h2>Étiquettes de rétention (échantillon de {lb['sampled']} anciens fichiers)</h2>"
                  f"<p>Étiquetés : {lb['labeled']} · Non étiquetés : {lb['none']} · "
                  f"Illisibles : {lb['unknown']}</p>")  # fmt: skip
    return f"""<!doctype html><html lang="fr"><meta charset="utf-8">
<title>Audit ShareCellar</title>
<style>body{{font:15px/1.5 system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;color:#1b2430}}
table{{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}}th,td{{padding:.4rem .6rem;border-bottom:1px solid #dde3ea;text-align:left}}
th{{background:#f1f4f8}}h1{{margin-bottom:0}}.muted{{color:#5b6b7c}}</style>
<h1>Audit ShareCellar</h1>
<p class="muted">Généré le {e(d["generated"])} — lecture seule : rien n'a été modifié.
Total analysé : {d["totals"]["files"]} fichiers, {human_size(d["totals"]["bytes"])}.</p>
<h2>Ce qui pourrait partir sur le NAS</h2>{buckets}
<p class="muted">* Sur la base du tarif public de Microsoft de {PRICE_PER_GB_MONTH} $/Go/mois pour le stockage supplémentaire.
Les fichiers avec étiquette de rétention ou conservation légale sont exclus à l'exécution et ne sont pas déduits ici.</p>
<h2>Par bibliothèque</h2>{libs}
<h2>Principaux dossiers (fichiers de plus de 1 an)</h2>{folders}
<h2>Plus gros anciens fichiers</h2>{large}
<h2>Fichiers à surveiller</h2>{problems}{labels}
</html>"""
