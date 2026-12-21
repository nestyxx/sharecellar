# ShareCellar

> Keep SharePoint for daily work. Move what nobody touches anymore to the NAS you already paid for.

ShareCellar is a self-hosted Docker service that archives SharePoint files **not modified for N years** to a NAS (Synology first), **verifies the copy by hash**, deletes the file from SharePoint to free quota, leaves a **shortcut** in its place, and keeps a **permanent audit journal**. A small **LAN-only web interface** lets you pin folders ("never archive"), set custom retention, search the archive and restore files.

[Français](README.fr.md) · [Docs](docs/) · [Wiki](https://github.com/nestyxx/sharecellar/wiki) · License: Apache-2.0

> **Status: v0.1 — pre-release.** The engine, CLI, web UI and tests are in place and exercised against an in-memory Microsoft Graph double (61 automated tests incl. crash recovery). It has **not yet been validated against a real tenant**: see [docs/testing.md](docs/testing.md) and [Known unknowns](#known-unknowns). Start in `dry-run`.

## Why

Small organisations that move everything to SharePoint hit the tenant quota (1 TB + 10 GB per licence) or a reasonable file count, and extra Microsoft storage is billed per GB per month. Most of them already own a NAS whose storage is paid for. ShareCellar uses it as a "cellar" (cold storage) for old files.

## How it works

```
SharePoint library ──delta──▶ local inventory (SQLite) ──age ≥ retention──▶ candidates
   candidate:  download (ranged, resumable) ─▶ verify size + quickXorHash ─▶ atomic move to NAS + sidecar JSON
               ─▶ delete in SharePoint (conditional on ETag) ─▶ leave a shortcut (… (archivé).url)
   every step: persisted in SQLite (resume after any crash) + one line in the audit journal
```

Safety, in layers:

| Layer | What it does |
|---|---|
| **Mode** | `dry-run` (default) → `copy` (pilot: copy + verify, SharePoint never touched) → `live` |
| **Two keys** | `live` also needs `safety.allow_deletions: true`; the HTTP client itself refuses any non-GET call otherwise |
| **First deletion gate** | Deletions stay blocked until you review a `plan` and run `confirm-deletions <plan-id>` (or confirm in the UI with your password) |
| **Verified copy** | Size + quickXorHash must match; a mismatch deletes nothing |
| **Conditional delete** | `If-Match: <ETag>`: a file edited meanwhile survives |
| **Limits** | `max_deletions_per_run`, error-rate circuit breaker, kill-switch file (`STOP`) |
| **Exclusions** | globs, checked-out files, pinned paths, Purview retention labels (unreadable ⇒ skipped), existing shortcuts |
| **Permissions** | Entra app with `Sites.Selected`, per-site `read` role during tests (technically cannot write) |
| **Audit** | append-only JSONL + readable log, hash-chained so tampering is detectable (`audit-verify`) |

## Quick look (no tenant needed)

```bash
pip install .            # Python ≥ 3.11
sharecellar demo         # fake SharePoint + the real engine and web UI → http://127.0.0.1:8080
```

## Install on a NAS

1. Create the Entra app and grant it **read** access to **one test site** — [docs/entra-setup.md](docs/entra-setup.md) (script: `scripts/New-ShareCellarApp.ps1`).
2. Deploy the container with Container Manager — [docs/synology.md](docs/synology.md) (`docker-compose.example.yml`, `config.example.yaml`).
3. `sharecellar auth-check`, then `sharecellar audit` (read-only report: how much could move, by age bucket).
4. `sharecellar plan` → `run` in `dry-run` → `copy` → `live`. Follow the protocol in [docs/testing.md](docs/testing.md).
5. Create a web UI user: `docker exec -it sharecellar sharecellar user add admin` (no default password exists).

## CLI

`auth-check` · `sync` · `audit` · `plan` · `run [--mode]` · `confirm-deletions` · `revoke-deletions` · `restore <ref>` · `status` · `audit-verify` · `stop` / `resume` · `user` · `serve` · `demo`

## Honest limitations

- Shortcuts are `.url` files pointing to a UNC path (`\\NAS\share\…`): they work **on Windows machines on the LAN or VPN only** — not from the web, Teams, Mac or mobile. Access rights are those of the NAS, not SharePoint.
- Archived files leave SharePoint search, Copilot and content indexing.
- Not preserved: full version *content* (the version list is recorded), sharing-link URLs, comments, co-authoring state. See the sidecar's `not_preserved` field.
- Windows creation time cannot be set on Linux; it is stored in the sidecar. Modification time is preserved.
- Files under a Purview retention policy/label or legal hold must not be deleted: labels are read through Graph when possible; **legal holds are not visible through Graph** — exclude those sites/libraries from the config.
- A retention policy that preserves deleted content (Preservation Hold Library) can keep the quota used even after deletion. Test on your tenant.
- v0.1 processes files one at a time (no parallel transfers).

## Known unknowns

Verified only against the in-memory double, to be confirmed on a real tenant (tracked in [docs/testing.md](docs/testing.md)): `.url` shortcuts syncing and opening from OneDrive; `permanentDelete` under `Sites.Selected`; reading `retentionLabel` with `Sites.Selected`; quickXorHash equality with SharePoint's value on real files; quota actually dropping.

## Development

```bash
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
pytest && ruff check src tests
git config core.hooksPath .githooks     # secret scan before each commit
```

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md).
