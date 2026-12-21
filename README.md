<div align="center">

# ShareCellar

**Keep SharePoint for daily work. Move what nobody touches anymore to the NAS you already paid for.**

[![CI](https://github.com/nestyxx/sharecellar/actions/workflows/ci.yml/badge.svg)](https://github.com/nestyxx/sharecellar/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
![Docker](https://img.shields.io/badge/docker-amd64%20%7C%20arm64-2496ED)
![Status](https://img.shields.io/badge/status-pre--release%20v0.2-orange)

[Français](README.fr.md) · [Documentation](docs/) · [Documentation en français](docs/fr/) · [Changelog](CHANGELOG.md)

<img src="docs/img/ui-overview.jpg" alt="ShareCellar web interface" width="720">

</div>

ShareCellar is a self-hosted Docker service. It archives SharePoint files **not modified for N years** to a NAS
(Synology first), **verifies every copy by hash**, deletes the file from SharePoint to free quota, leaves a
**shortcut** in its place and keeps a **permanent, tamper-evident audit journal** of everything it does.
A **LAN-only web interface** lets you pin folders ("never archive"), set a retention per folder, archive **several
SharePoint sites** each with its own retention and NAS folder, search the archive, restore files and read the full
history. Your files land **at the root of the NAS folder you choose**, in their original structure, next to a plain-text
`logs/` folder you can read without any tool.

> **Status: v0.2, pre-release.** The engine, CLI, web UI and 110+ automated tests (including crash recovery) run against
> an in-memory Microsoft Graph double, and the whole chain (copy, hash check, deletion, quota, restore, work on the NAS)
> has been exercised on a real tenant's dedicated test site. Validation on production data is still in progress,
> read-only first — see [docs/testing.md](docs/testing.md) and [Known unknowns](#known-unknowns). **Start in `dry-run`.**

## Why

Small organisations that move everything to SharePoint hit the tenant quota (1 TB + 10 GB per licence) and extra
storage is billed per GB per month, while they already own a NAS. ShareCellar uses the NAS as a cold-storage
"cellar" for old files, without rclone or any third-party SaaS: it talks to Microsoft Graph directly with a
least-privilege Entra app (`Sites.Selected`).

## How it works

```
SharePoint library ──delta──▶ local inventory (SQLite) ──age ≥ retention──▶ candidates
   candidate:  download (ranged, resumable) ─▶ verify size + quickXorHash ─▶ atomic move to the NAS + sidecar JSON
               ─▶ delete in SharePoint (conditional on the ETag) ─▶ leave a shortcut "name (archivé).url"
   every step: persisted in SQLite (resume after any crash) + one line in the permanent journal
```

## Safety, in layers

| Layer | What it does |
|---|---|
| **Read-only Entra grant** | Test with the `read` role: Microsoft itself refuses any write |
| **Mode** | `dry-run` (default) → `copy` (copy + verify, SharePoint never written) → `live` |
| **Two keys** | `live` also needs `safety.allow_deletions: true`; the HTTP client rejects any non-GET call otherwise |
| **First-deletion gate** | Deletions stay blocked until a reviewed `plan` is confirmed (`confirm-deletions`, or the UI with your password) |
| **Verified copy** | Size + quickXorHash must match; a mismatch deletes nothing |
| **Conditional delete** | `If-Match: <ETag>`: a file edited in the meantime survives |
| **Limits** | `max_deletions_per_run`, error-rate circuit breaker, kill-switch file, "emergency stop" button |
| **Exclusions** | globs, checked-out files, pinned paths, Purview retention labels (unreadable ⇒ skipped), existing shortcuts |
| **Journal** | `<archive>/logs/journal.log` (human-readable, day by day) + `journal.jsonl` (SHA-256 hash chain, `audit-verify`); never rotated, readable and downloadable from the UI |

## What you get on the NAS

```
\\NAS\archives\
├── Clients\ , Finance\ , …        your SharePoint folders, same names, same structure (at the root)
├── logs\
│   ├── journal.log                 everything that happens, day by day, readable by a human
│   ├── runs.log                    one line per run
│   └── runs\2026-12-21_0200_run-007.log
└── .sharecellar\                  internal (hidden): metadata of each file, temporary downloads
```

Several sites? Each gets its own folder and retention, chosen in the web interface (*Settings → Add a SharePoint site*)
— see [docs/layout-and-logs.md](docs/layout-and-logs.md).

## Quick look (no tenant needed)

```bash
pip install .            # Python ≥ 3.11
sharecellar demo         # fake SharePoint + the real engine and web UI → http://127.0.0.1:8080
```

## Install on a NAS

1. Create the Entra app and grant it **read** access to the site — [docs/entra-setup.md](docs/entra-setup.md)
   (script: `scripts/New-ShareCellarApp.ps1`).
2. Deploy the container — [docs/synology.md](docs/synology.md) (`docker-compose.example.yml`, `config.example.yaml`).
3. `sharecellar auth-check`, then `sharecellar audit` (read-only report: how much could move, by age bucket).
4. `plan` → `run` in `dry-run` → `copy` → `live`, following [docs/testing.md](docs/testing.md).
5. Create a web user: `docker exec -it sharecellar sharecellar user add admin` (there is no default password), then open
   `http://<nas>:8080`: sites, retention, schedule and the NAS path of shortcuts are managed under *Settings*.
6. Optional automatic updates: [docs/updates.md](docs/updates.md).

## CLI

`auth-check` · `sync` · `audit` · `plan` · `run [--mode]` · `confirm-deletions` · `revoke-deletions` · `restore <ref>` ·
`status` · `audit-verify` · `stop` / `resume` · `user` · `serve` · `demo` · `testdata`

## Documentation

| | |
|---|---|
| [User guide](docs/user-guide.md) | the web interface, page by page |
| [Layout, logs and multi-site settings](docs/layout-and-logs.md) | what is written on the NAS, reading the logs, several sites |
| [Architecture and decisions](docs/architecture.md) | stack, state machine, Graph assumptions |
| [Entra app setup](docs/entra-setup.md) | script or portal, read-only first |
| [Synology deployment](docs/synology.md) | folders, compose, SMB, rollback |
| [Updates](docs/updates.md) | automatic updates, pinning, rollback |
| [Working on archived files](docs/nas-edits.md) | editing on the NAS, pushing back to SharePoint, folder restore |
| [Configuration](docs/configuration.md) | every key of `config.yaml` |
| [Security model](docs/security.md) | threats, controls, residual risks |
| [Test protocol](docs/testing.md) | read-only first, phase by phase |
| [FAQ](docs/faq.md) | common questions |

All the documentation is available in French in [`docs/fr/`](docs/fr/).

## Honest limitations

- Shortcuts are `.url` files pointing to a UNC path (`\\NAS\share\…`): they work **on Windows machines on the LAN or VPN only**
  — not from the web, Teams, Mac or mobile. Access rights are those of the NAS, not SharePoint.
- Archived files leave SharePoint search, Copilot and content indexing.
- Not preserved: full version *content* (the version list is recorded), sharing-link URLs, comments, co-authoring state
  (see the sidecar's `not_preserved` field).
- Windows creation time cannot be set on Linux; it is stored in the sidecar. Modification time is preserved.
- Files under a Purview retention policy/label or a legal hold must not be deleted: labels are read through Graph when
  possible; **legal holds are not visible through Graph** — exclude those sites/libraries.
- A retention policy that preserves deleted content (Preservation Hold Library) can keep the quota used. Test on your tenant.
- Files are processed one at a time (no parallel transfers).

## Known unknowns

Confirmed on a real tenant's test site: quickXorHash equals SharePoint's value, `permanentDelete` works with the
`write` role and the quota drops at once, checked-out files are detected (with an explicit `$select`).
Still to confirm ([docs/testing.md](docs/testing.md)): `.url` shortcuts synced by OneDrive and opened from a LAN PC;
reading `retentionLabel` with `Sites.Selected` on labelled files; behaviour with a retention policy that preserves
deleted content; very large libraries (hundreds of thousands of items).

## Development

```bash
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
pytest && ruff check src tests
git config core.hooksPath .githooks     # secret scan before each commit
```

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md). Licensed under Apache-2.0.
