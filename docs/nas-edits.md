# Working on archived files (on the NAS)

*Version française : [fr/nas-edits.md](fr/nas-edits.md)*

SharePoint is for today's work; the NAS holds what nobody touched for years. Sometimes someone must open an
old file and change it. The shortcut (`name (archivé).url`) opens the file **on the NAS**, over the LAN or VPN,
and it can be edited there. ShareCellar takes that into account instead of fighting it.

## What ShareCellar does

Every `scan_minutes` (15 by default) it compares each archived file with the catalog: size and date first, and
the hash only when they differ (so a large archive costs a few `stat` calls, not a re-read).

| Situation | What happens |
|---|---|
| Untouched | nothing |
| Only the date changed (copied, touched), same content | ignored |
| **Content edited on the NAS** | flagged **"Modified on the NAS"** (web UI, overview counter) and journaled (`nas_modified`) |
| Edit undone (same content again) | flag removed |
| File deleted or renamed on the NAS | flagged "Missing on the NAS" (`nas_missing`); nothing destructive is done |

The scan never writes to SharePoint.

## Two ways to bring it back (setting `nas_edits.mode`)

```yaml
nas_edits:
  mode: manual        # manual (default) | auto
  settle_minutes: 30  # auto: how long the file must be left alone before it goes back
  scan_minutes: 15
```

- **`manual`**: the file stays on the NAS, flagged. Someone presses **Push the NAS version back** in the
  *Catalog* (filter "Modified on the NAS"). The edited version is uploaded to its original place, verified by hash,
  dated with its real last modification, and the shortcut is removed.
- **`auto`**: once a file has been left alone for `settle_minutes` (so a document still open in Word is not
  uploaded half-way), it goes back by itself. It is active again, so it belongs in SharePoint. The retention
  clock restarts: it will be archived again only after another full retention period without changes.

In both modes the rule is the same as for any restore: the upload is verified (size + quickXorHash) before the
shortcut is removed; if the original location already holds a different file, nothing is overwritten (the
error is shown in the catalog; auto mode gives up after 3 attempts and leaves the decision to a person).
Pushing back needs `live` mode with `safety.allow_deletions: true` (it removes the shortcut).

## Bringing a whole folder back

*Explorer → ⋯ → Restore folder…* shows how many archived files and how many bytes it concerns (and how many were
edited on the NAS), and asks for confirmation. Files edited on the NAS go back **as edited**. Folders above 5 000
files must be restored in smaller pieces.

## Permissions on the NAS

People who must be able to edit archived files need **write** access to the archive share (the shortcut opens the
file in place). Everything else about the share still applies: back it up, and keep the `logs/` and `.sharecellar/` folders
writable by the service account only (read-only for everybody else).
