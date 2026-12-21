<div align="center">

# ShareCellar

**Keep SharePoint for daily work. Move what nobody touches anymore to the NAS you already paid for.**

[![CI](https://github.com/nestyxx/sharecellar/actions/workflows/ci.yml/badge.svg)](https://github.com/nestyxx/sharecellar/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
![Docker](https://img.shields.io/badge/docker-amd64%20%7C%20arm64-2496ED)
![Status](https://img.shields.io/badge/status-pre--release%20v0.1-orange)

[Français](README.fr.md) · [Documentation](docs/) · [Wiki sources](docs/wiki/) · [Changelog](CHANGELOG.md)

<img src="docs/img/ui-overview.jpg" alt="ShareCellar web interface" width="720">

</div>

ShareCellar is a self-hosted Docker service. It archives SharePoint files **not modified for N years** to a NAS
(Synology first), **verifies every copy by hash**, deletes the file from SharePoint to free quota, leaves a
**shortcut** in its place and keeps a **permanent, tamper-evident audit journal** of everything it does.
A **LAN-only web interface** lets you pin folders ("never archive"), set a retention per folder, search the archive,
restore files and read the full history.

> **Status: v0.1, pre-release.** The engine, CLI, web UI and 65 automated tests (including crash recovery) run against
> an in-memory Microsoft Graph double. Validation on a real tenant is in progress, read-only first — see
> [docs/testing.md](docs/testing.md) and [Known unknowns](#known-unknowns). **Start in `dry-run`.**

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
| **Journal** | `<archive>/_ShareCellar/journal/audit.log` (readable) + `audit.jsonl` (SHA-256 hash chain, `audit-verify`); never rotated, downloadable from the UI |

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
5. Create a web user: `docker exec -it sharecellar sharecellar user add admin` (there is no default password).
6. Optional automatic updates: [docs/updates.md](docs/updates.md).

## CLI

`auth-check` · `sync` · `audit` · `plan` · `run [--mode]` · `confirm-deletions` · `revoke-deletions` · `restore <ref>` ·
`status` · `audit-verify` · `stop` / `resume` · `user` · `serve` · `demo` · `testdata`

## Documentation

| | |
|---|---|
| [Architecture and decisions](docs/architecture.md) | stack, state machine, Graph assumptions |
| [Entra app setup](docs/entra-setup.md) | script or portal, read-only first |
| [Synology deployment](docs/synology.md) | folders, compose, SMB, rollback |
| [Updates](docs/updates.md) | automatic updates, pinning, rollback |
| [Working on archived files](docs/nas-edits.md) | editing on the NAS, pushing back to SharePoint, folder restore |
| [Configuration](docs/configuration.md) | every key of `config.yaml` |
| [Security model](docs/security.md) | threats, controls, residual risks |
| [Test protocol](docs/testing.md) | read-only first, phase by phase |
| [FAQ](docs/faq.md) · [Wiki sources](docs/wiki/) | user guide, deployment guide (FR + EN) |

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
- v0.1 processes files one at a time (no parallel transfers).

## Known unknowns

Verified only against the in-memory double, to be confirmed on a real tenant ([docs/testing.md](docs/testing.md)):
`.url` shortcuts syncing and opening from OneDrive; `permanentDelete` under `Sites.Selected`; reading `retentionLabel`
with `Sites.Selected`; quickXorHash equality with SharePoint's value on real files; the quota actually dropping.

## Development

```bash
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
pytest && ruff check src tests
git config core.hooksPath .githooks     # secret scan before each commit
```

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md). Licensed under Apache-2.0.
