# User guide — the ShareCellar web interface

*Version française : [fr/user-guide.md](fr/user-guide.md)*

For the people who use the interface at the customer's site.

## 1. What it does

SharePoint keeps your working documents. Files that **nobody has modified for several years** (3 by default) are moved
automatically, overnight, to your company's storage server (the NAS). SharePoint keeps a small **shortcut** with the same
name followed by "(archivé)". The interface lets you stay in control: "never archive this folder", find an archived file,
put it back in SharePoint, change settings.

## 2. Signing in

Open the address your IT provider gave you (for example `http://nas-client:8080`) from a computer **on the company
network or VPN**. There is **no default account**: ask your administrator to create yours (12+ characters). The interface
is not reachable from the Internet, by design. In the lower-left corner: dark/light theme, language, password change
(click your name), sign out.

## 3. Mode banner (Overview)

**DRY-RUN**: simulation, nothing is copied or deleted · **COPY**: files copied and verified to the NAS, SharePoint
untouched · **LIVE**: verified files are deleted from SharePoint and replaced by a shortcut.

## 4. The pages

| Page | What you do there |
|---|---|
| **Overview** | Mode, archived files, space freed, next run, work done on the NAS, one card per SharePoint site (NAS folder, retention, quota), recent runs. Buttons: *Run now*, *Refresh inventory*, *Emergency stop* |
| **Explorer** | Browse a library. Status per item: **active** (the arrow shows when it becomes archivable), **archivable**, **pinned** (never archived), **archived**. Right-click or `⋯`: *Never archive*, *Custom retention…*, *Archive now*, *Restore*, *Restore folder…*, *Open in SharePoint* |
| **Catalog** | Every file ShareCellar knows about. Filters: archived, **modified on the NAS**, copied, failed, skipped. Search by name or path. *Restore*, *Push the NAS version back*, *Retry* |
| **Journal** | *Journal*: every action, filterable. *Runs*: one line per run. *Log files*: the plain-text files stored on the NAS (`logs/`), to view or download. *Verify integrity* proves the journal was not altered |
| **Rules** | Your pins and per-folder retentions; export as YAML |
| **Plan & authorization** | What would be archived at the next run. Deletions in SharePoint stay blocked until an administrator authorizes them here (password required) |
| **Settings** | See below |

## 5. Settings

- **SharePoint sites**: the list of archived sites with their libraries, NAS folder, retention and last inventory.
  *Add a SharePoint site* → paste the address → *Find the site* → tick the libraries, choose the NAS folder (automatic,
  root, sub-folder) and the retention → the preview shows the exact path on the NAS → *Save*. A switch pauses a site;
  *Edit* changes it; the bin removes it from the configuration (not possible while it holds archived files).
- **General**: default retention, schedule (daily, weekly or a cron expression), what to do when a file is edited on the
  NAS (manual or automatic push back), network path used in shortcuts (`\\NAS\archives`).
- **Security and storage**: read-only view of what is fixed in `config.yaml` (mode, deletions allowed, deletion
  method, archive folder, logs folder).

Everything saved here applies immediately, no restart. See [layout-and-logs.md](layout-and-logs.md).

## 6. Finding and opening an archived file

In SharePoint, search the name and double-click `Name (archivé).url`: the file opens from the NAS — **on Windows PCs on
the company network/VPN only** (not browser-only, Teams, Mac or phone). In ShareCellar: **Catalog**, search by name or
path, **Restore** to put it back. You can also browse `\\NAS\archives` directly: the files are there, in their
original folders. Archived content is no longer found by SharePoint search or Copilot.

## 7. Good practice

- Pin working folders and anything under a legal retention obligation **before** LIVE mode.
- Do not rename or move the `(archivé).url` shortcuts.
- Edited a file on the NAS? ShareCellar notices (*Catalog → Modified on the NAS*) and pushes it back, see
  [nas-edits.md](nas-edits.md).
- A failed file: *Catalog → Failed → Retry*, or contact your IT provider with the run number. The run detail is in
  `logs/runs/`.
