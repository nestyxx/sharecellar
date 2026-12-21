# Changelog

All notable changes are documented here. Format based on Keep a Changelog; versions follow SemVer.

## [0.1.5] - 2026-12-21

### Fixed
- `confirm-deletions` crashed inside a container whose uid has no passwd entry (Synology service accounts).
- `sharecellar restore` now pushes the NAS-edited version of a file edited on the NAS, like the web UI does, instead of refusing.

## [0.1.4] - 2026-12-21

### Fixed
- **Safety:** a file copied earlier (copy mode, or an interrupted run) was deleted without re-checking the rules. A folder pinned ("never archive"), a longer retention, a Purview label applied after the copy, were all ignored at deletion time. The decision rules are now re-applied right before each deletion; the NAS copy is removed and the file is skipped.

## [0.1.3] - 2026-12-21

### Fixed
- **Safety:** a file checked out in SharePoint was never recognised as such: Graph returns the `publication` facet neither in delta nor in a plain item read (found on the first real test site). `get_item` now selects it explicitly, and the deletion step re-checks it right before deleting (the verified copy on the NAS is removed and the file is skipped).

## [0.1.2] - 2026-12-21

### Added
- Work on the NAS: archived files edited in place are detected (size/date, then hash), flagged "Modified on the NAS" and journaled; `nas_edits.mode` `manual` (push back from the UI) or `auto` (push back once left alone); pushed files are dated with their real last modification and the retention clock restarts. Restore a whole folder from the UI (preview, then confirm). See `docs/nas-edits.md`.
- `testdata`: richer tree (creation date older than modification date, a working folder to pin, duplicates).

### Fixed
- The checked-out state is not reported by Graph delta (verified on a real tenant): the fake Graph now behaves the same and the archiver's live re-check is covered by a test.

## [0.1.1] - 2026-12-21

### Fixed
- Inventory: path reconstruction was quadratic on large libraries (a 180 000-item site kept one CPU busy for hours after the crawl). Paths are now computed in linear time; regression tests added.

## [0.1.0] - 2026-12-21

### Added
- Permanent journal stored next to the archive (`<archive>/_ShareCellar/journal/`), with event lines for runs, rule changes, logins, emergency stop, confirmations and service starts (with the version); downloadable (`.log`, `.jsonl`) from the web UI.
- Web UI restyled in the internal "Obsidian" design (side menu, flat cards, Material Symbols, self-hosted fonts, light/dark theme).
- `docker-compose.autoupdate.yml` (Watchtower, opt-in by label) and `docs/updates.md` (automatic updates, pinning, rollback).
- Entra script: `-UseDeviceCode` and `-AccessToken`; fixed a variable that shadowed the `-Role` parameter.
- Archiving engine: delta-based inventory, per-file resumable state machine (detected → downloading → verified → stored → deleted → archived), streaming ranged download, quickXorHash verification, atomic placement with sidecar metadata, ETag-conditional deletion, shortcut creation, verified restore.
- Modes `dry-run` (default), `copy` (pilot) and `live`, with two-key gate and first-deletion confirmation.
- Append-only, hash-chained audit journal (JSONL + readable log) and `audit-verify`.
- CLI: `auth-check`, `sync`, `audit` (CSV + HTML), `plan`, `run`, `confirm-deletions`, `restore`, `status`, `stop`/`resume`, `user`, `serve`, `demo`, `testdata`.
- Web UI (FR/EN): tree explorer with statuses, pin ("never archive"), per-folder retention, archive now, restore, catalog search, journal, plan and authorization, emergency stop. LAN-only, local accounts, no default password.
- Docker image (amd64 + arm64), compose and config examples, GitHub Actions (tests, lint, secret scan, image, wiki sync), PowerShell script for the Entra app (read-only grant by default).
- In-memory Graph double and demo mode; 65 automated tests including crash recovery.

### Not yet validated
- Everything against a real tenant (see docs/testing.md): `.url` shortcut behaviour, `permanentDelete` under `Sites.Selected`, `retentionLabel` access, quickXorHash equality on real files, quota effect.
