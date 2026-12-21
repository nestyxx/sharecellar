# Configuration reference

*Version française : [fr/configuration.md](fr/configuration.md)*

File: `/config/config.yaml` (override with `-c` or `SHARECELLAR_CONFIG`). Validated at start with explicit messages, e.g.
`defaults.retention: invalid duration 'three years' (expected e.g. 90d, 18m, 3y)`.
See [`config.example.yaml`](../config.example.yaml).

| Key | Default | Meaning |
|---|---|---|
| `tenant_id`, `client_id` | — | Entra tenant and application ids |
| `auth.type` | `certificate` | `certificate` (`cert_path` + `key_path`, PEM) or `secret` (`client_secret_file` or `client_secret_env`; never inline) |
| `data_dir` | `/data` | SQLite state, reports, session key |
| `journal_dir` | `<destination.root>/logs` | Readable logs (`journal.log`, `runs.log`, `runs/`) and the hash-chained `journal.jsonl`. Kept with the archive, never rotated. See [layout-and-logs.md](layout-and-logs.md) |
| `destination.root` | `/archive` | Mounted NAS folder (the cellar). Files are written at its root; `logs/` and `.sharecellar/` are reserved |
| `destination.sidecars` | `hidden` | `hidden`: metadata in `.sharecellar/metadata/…json` · `beside`: `<name>.scmeta.json` next to each file |
| `destination.unc_prefix` | `""` | Path shown in shortcuts, e.g. `\\NAS\Archives\SharePoint`. No drive letters. |
| `destination.max_path_length` | 240 | Longest archive-relative path; longer components are shortened with a stable hash. 240 keeps UNC paths usable in Explorer. |
| `defaults.retention` | `3y` | `Nd`, `Nm`, `Ny` — measured on `lastModifiedDateTime` (never the access date) |
| `defaults.mode` | `dry-run` | `dry-run` · `copy` · `live` |
| `defaults.max_deletions_per_run` | 200 | Hard cap on deletions in one run |
| `defaults.schedule` | `0 2 * * *` | Cron (container time zone) |
| `defaults.min_size_bytes` / `max_file_size_gb` | 0 / 250 | Size filters |
| `nas_edits.mode` | `manual` | What to do when an archived file is edited on the NAS: `manual` (flag it, push back on request) or `auto` (push back once left alone). See [nas-edits.md](nas-edits.md) |
| `nas_edits.settle_minutes` / `scan_minutes` | 30 / 15 | `auto`: quiet time before pushing back / how often the NAS is scanned |
| `safety.allow_deletions` | `false` | Second key for `live` |
| `safety.deletion_method` | `recycle_bin` | `recycle_bin` (plain DELETE, recoverable) or `permanent` (frees quota at once) |
| `safety.on_label_unreadable` | `skip` | When a Purview label cannot be read: skip (safe) or ignore |
| `safety.kill_switch_file` | `/data/STOP` | If this file exists, runs stop at the next step |
| `safety.error_rate_threshold` / `_min_samples` | 0.2 / 10 | Abort a run when errors/processed exceeds the threshold |
| `limits.*` | 16 MB, 6, 120 s | Download chunk, retries on 429/5xx, request timeout |
| `stub.type` / `stub.suffix` | `url` / ` (archivé).url` | Shortcut format and name suffix (`txt` writes a plain-text pointer instead) |
| `web.*` | port 8080, `fr` | UI. `allowed_networks` defaults to private ranges only. |
| `sites[].url` | — | `https://<tenant>.sharepoint.com/sites/<name>` |
| `sites[].label` | site name | Display name (also used for the automatic NAS folder when there are several sites) |
| `sites[].enabled` | `true` | `false` pauses the site: not synced, not archived |
| `sites[].folder` | automatic | NAS folder of the site: `""` = root, `Name` = sub-folder, omitted = automatic (root with one site, site name otherwise) |
| `sites[].retention` | — | Per-site default |
| `sites[].libraries[]` | required | **Explicit list**; nothing is touched unless listed. `name`, optional `retention`, `exclude` globs, `folder` (sub-folder; default: none if the site has one library, the library name otherwise) |

Precedence of retention: **UI folder rule > library > site > default**.

Globs: `*` within a folder, `**` across folders, a pattern without `/` matches the file name anywhere, case-insensitive. Paths are relative to the library root.

## Environment

| Variable | Effect |
|---|---|
| `SHARECELLAR_CONFIG` | Config path |
| `SHARECELLAR_FORCE_DRY_RUN=1` | Forces `dry-run` whatever the config says (use while testing) |
| `SHARECELLAR_NEW_PASSWORD` | Non-interactive `sharecellar user add` |
| `SHARECELLAR_DEBUG=1` | Exposes the OpenAPI schema at `/api/openapi.json` |

## Settings edited in the web interface

The *Settings* page writes `sites`, `defaults.retention`, `defaults.schedule`, `nas_edits` and `destination.unc_prefix` to `/data/settings.yaml`, which overrides `config.yaml` for these keys only. Mode, safety, authentication and paths stay in `config.yaml`. See [layout-and-logs.md](layout-and-logs.md#settings-page-and-multi-site).

## Rules created in the UI

Stored in the database ("never archive" pins and per-folder retention), inherited by sub-items, exportable with the *Rules → Export* button as YAML. The config file stays the source of truth for global settings.
