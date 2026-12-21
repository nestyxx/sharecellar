# Layout on the NAS, logs and multi-site settings

*Version française : [fr/layout-and-logs.md](fr/layout-and-logs.md)*

## What the archive folder looks like

The folder you mount as `/archive` (the "cellar") holds your files **exactly as they were in SharePoint**, at its root,
next to two reserved items:

```
\\NAS\archives\
├── Clients\                     ← your SharePoint folders, untouched names and structure
├── Finance\
├── logs\                        ← readable logs (see below)
└── .sharecellar\                ← internal: temporary downloads + metadata (hidden)
```

With **one site and one library** (the common case) the files sit at the root, as above. As soon as you archive
several sites or libraries, ShareCellar adds one folder level so they can never mix:

| Configuration | Where the files go |
|---|---|
| 1 site, 1 library | `<root>/<path in SharePoint>` |
| 1 site, 2 libraries | `<root>/<library>/<path>` |
| 2 sites, 1 library each | `<root>/<site name>/<path>` |
| 2 sites, several libraries | `<root>/<site name>/<library>/<path>` |

You can override this with `folder` on a site or a library (an empty string `""` means "the root"):

```yaml
sites:
  - url: https://contoso.sharepoint.com/sites/Finance
    folder: ""                 # Finance files directly at the root
    libraries: [{name: Documents}]
  - url: https://contoso.sharepoint.com/sites/Management
    folder: Management         # …and these in \\NAS\archives\Management\
    libraries: [{name: Documents}]
```

ShareCellar **refuses to start** (and the settings page refuses to save) when two libraries would land in the same or
in nested folders, with a message saying which ones. Folder names cannot contain `..` or `<>:"|?*`, nor start with
`logs` or `.sharecellar`. If a SharePoint library itself contains a top-level folder called `logs`, it is stored as
`logs (SharePoint)` so it cannot be confused with the logs.

Changing a `folder` later does **not** move files that are already archived (they keep the path recorded in the
catalog); it applies to new archives. Decide before the first `live` run.

### The hidden `.sharecellar` folder

Per-file metadata (SharePoint ids and URL, authors, dates, hash, version list, permission summary, retention label)
is written to `.sharecellar/metadata/<same path>.json` so your folders contain **only your files**. If you prefer the
old behaviour (a `<name>.scmeta.json` next to each file), set `destination.sidecars: beside`. Back up `.sharecellar`
with the rest: it is how a file is linked back to its SharePoint location on restore.

## The `logs` folder

Everything ShareCellar does is written, in plain text, to `<archive>/logs/`:

| File | What it is |
|---|---|
| `journal.log` | **Read this one.** Every action, day by day, one line each: when, which run, what happened, which file, how big |
| `runs.log` | One line per run: start time, mode, result, counts |
| `runs/2026-12-21_0200_run-007.log` | The detail of a single run (same format as `journal.log`, only that run) |
| `journal.jsonl` | The tamper-evident version (SHA-256 hash chain, `sharecellar audit-verify`). Machine-readable, never edit |

Example `journal.log`:

```
--- 2026-12-21 ---
2026-12-21 02:00:01  #7   == Run #7 starts (live, scheduled) ==
2026-12-21 02:00:09  #7   Copied                   Finance/Budget 2018.xlsx · 1.2 MiB
2026-12-21 02:00:09  #7   Verified                 Finance/Budget 2018.xlsx · 1.2 MiB · size + quickXorHash match
2026-12-21 02:00:10  #7   Deleted from SharePoint  Finance/Budget 2018.xlsx · 1.2 MiB
2026-12-21 02:00:10  #7   Shortcut created        Finance/Budget 2018.xlsx
2026-12-21 02:03:44  #7   == Run #7 finished: ok — 59 candidates, 52 archived, 7 skipped, 0 errors ==
```

The files are never rotated or purged: they are your audit trail. They are written in the language of the web
interface (`web.language`), with times in the container's time zone (set `TZ`). With several sites, each line carries
a `[site]` prefix. The same files can be read and downloaded from the web interface (*Journal → Log files*).

Upgrading from 0.1: at the first start the old `_ShareCellar/journal/` (or `data/audit`) content is moved to `logs/`
with the hash chain intact, and the old folder is removed once empty.

## Settings page and multi-site

*Settings* in the web interface lets an administrator:

- **add a SharePoint site**: paste its address, ShareCellar looks it up and lists its libraries; tick the ones to
  archive, pick the NAS folder (automatic, root, or a sub-folder), a retention for the site and, if needed, per
  library, plus exclusions. A live preview shows the exact NAS path files will land in, and refuses collisions;
- **pause** a site (it is neither synced nor archived), **edit** it, or **remove** it from the configuration (refused
  while it still has archived files: pause it instead, restores need it);
- set the **default retention**, the **schedule** (presets or any cron expression), the **NAS-edit** behaviour
  and the **network path** used in shortcuts.

Changes apply immediately, without restarting the container (the scheduler recomputes the next run).

### Where the settings are stored

`config.yaml` is mounted read-only (it also holds the certificate paths), so the web interface never rewrites it.
Its changes go to **`/data/settings.yaml`**, which is layered **on top of** `config.yaml` for these keys only:
`sites`, `defaults.retention`, `defaults.schedule`, `nas_edits`, `destination.unc_prefix`. The first time you save,
the running configuration is copied into the overlay. A `.bak` of the previous overlay is kept.

Everything that matters for safety stays in `config.yaml`, deliberately out of the web interface's reach:
`defaults.mode`, `safety.*` (allow_deletions, deletion method, limits), `auth`, `destination.root`, `web`. The
*Security and storage* tab shows them read-only.

> To go back to "`config.yaml` only", stop the container and delete `/data/settings.yaml`.
