# Changelog

All notable changes are documented here. Format based on Keep a Changelog; versions follow SemVer.

## [Unreleased] — 0.1.0

### Added
- Archiving engine: delta-based inventory, per-file resumable state machine (detected → downloading → verified → stored → deleted → archived), streaming ranged download, quickXorHash verification, atomic placement with sidecar metadata, ETag-conditional deletion, shortcut creation, verified restore.
- Modes `dry-run` (default), `copy` (pilot) and `live`, with two-key gate and first-deletion confirmation.
- Append-only, hash-chained audit journal (JSONL + readable log) and `audit-verify`.
- CLI: `auth-check`, `sync`, `audit` (CSV + HTML), `plan`, `run`, `confirm-deletions`, `restore`, `status`, `stop`/`resume`, `user`, `serve`, `demo`, `testdata`.
- Web UI (FR/EN): tree explorer with statuses, pin ("never archive"), per-folder retention, archive now, restore, catalog search, journal, plan and authorization, emergency stop. LAN-only, local accounts, no default password.
- Docker image (amd64 + arm64), compose and config examples, GitHub Actions (tests, lint, secret scan, image, wiki sync), PowerShell script for the Entra app (read-only grant by default).
- In-memory Graph double and demo mode; 61 automated tests including crash recovery.

### Not yet validated
- Everything against a real tenant (see docs/testing.md): `.url` shortcut behaviour, `permanentDelete` under `Sites.Selected`, `retentionLabel` access, quickXorHash equality on real files, quota effect.
