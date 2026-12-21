# FAQ

*Version française : [fr/faq.md](fr/faq.md)*

**Does it delete anything on first start?** No. The default mode is `dry-run`. Deleting needs `mode: live`, `safety.allow_deletions: true`, a reviewed plan, and an explicit confirmation.

**What date decides if a file is "old"?** `lastModifiedDateTime` only, never the access date. Editing a file restarts its clock.

**Where do the files go?** At the root of the NAS folder you chose, with the same folder structure as SharePoint (one extra folder level only when you archive several sites or libraries; see [layout-and-logs.md](layout-and-logs.md)). Metadata (ids, URL, authors, dates, hash, version list, permission summary, label) goes to a hidden `.sharecellar/` folder. Names are sanitised for SMB/ext4/Btrfs and normalised to Unicode NFC; collisions get a ` [id]` suffix.

**What do users see in SharePoint?** A small `<name> (archivé).url` next to where the file was (same name + a configurable suffix, so name search still finds it). Double-click on a Windows PC on the LAN/VPN opens the file from the NAS.

**Can the shortcut work from the browser, Teams, Mac or phone?** No: it points at an SMB path. That is the main trade-off of this design; see the limitations in the README.

**Will the quota really drop?** With `deletion_method: permanent`, yes unless a retention policy keeps a hidden copy. With `recycle_bin`, space returns when the recycle bin empties (≈ 93 days). Measure it in phase 4 of [testing.md](testing.md).

**What if someone edits a file while it is being archived?** The delete is conditional on the ETag recorded at copy time. If it changed, the SharePoint file is kept, the NAS copy is discarded and `skipped:modified_during_archive` is journaled.

**What if the NAS or container dies mid-run?** State is in SQLite after every step. Start again: it resumes (partial downloads continue from where they stopped, hashes are recomputed).

**How do I stop everything now?** `sharecellar stop` or the UI's emergency stop (creates the `STOP` file). `sharecellar resume` clears it.

**How do I undo?** See the rollback table in [synology.md](synology.md). `sharecellar restore <ref>` re-uploads a hash-verified file and removes its shortcut.

**Do you need Global Admin?** Only once, to grant consent and the per-site role. The running service uses a least-privilege app.

**Does it work with OneDrive or Teams files?** Teams files live in a SharePoint site library: yes, if you list that site/library. Personal OneDrive is out of scope.

**Is the journal ever purged?** Never by the tool. It is plain text in `<archive>/logs/`.

**Can I archive several SharePoint sites?** Yes, from the *Settings* page or `config.yaml`: each site gets its own retention and NAS folder.

**Can I change settings without touching files on the NAS?** Yes: sites, retention, schedule, NAS-edit mode and shortcut path are editable in the web interface and apply at once.
