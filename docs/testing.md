# Test protocol (read-only first)

*Version française : [fr/testing.md](fr/testing.md)*

**Rule: nothing is deleted from SharePoint during phases 0–3.** Only the test site designated for ShareCellar is ever used. Each destructive step has a documented way back.

Automated tests (`pytest`, no tenant) cover the engine against an in-memory Graph double: crash recovery at every step, hash mismatch, ETag change between copy and delete, kill switch, deletion caps, exclusions, restore, the web API and its security gates. The phases below validate what a double cannot: the real Microsoft services.

## Which site, which rights

| Phase | Site | Entra role | Writes to SharePoint |
|---|---|---|---|
| 1–2 (`auth-check`, `audit`, `plan`, dry-run) | the real site is fine | **`read`** | impossible (Microsoft refuses) |
| 3 (`copy`) | real site (limit it with `exclude`) or a test site | **`read`** | impossible |
| 0, `testdata`, 4 (`live`) | **dedicated test site only** | `write` on that site only | yes, on disposable files |

With `read`, a bug or a wrong configuration cannot modify SharePoint: the API rejects the call. Start there.

**Backdating files.** The last-modified date cannot be edited in the SharePoint UI, but Microsoft Graph accepts it
(`PATCH …/items/{id}` with `fileSystemInfo.lastModifiedDateTime`) on a site where the app has `write`. `sharecellar testdata`
does exactly that to create files that look 6, 8 or 9 years old, so the age rules can be tested for real. It refuses to
run on a site that is not in the configuration file and needs `--yes-write`.

## Phase 0 — shortcuts and Graph basics (manual, ~30 min, test site only)

Goal: know whether `.url` shortcuts to a UNC path work in a SharePoint library on your tenant, before relying on them.

1. In the test library, upload (browser *and* OneDrive sync client) these files, with the NAS name replaced:

   | File | Content |
   |---|---|
   | `t1.url` | `[InternetShortcut]` / `URL=file://NAS/Archives/test.txt` |
   | `t2.url` | `[InternetShortcut]` / `URL=file:////NAS/Archives/test.txt` |
   | `t3.url` | `[InternetShortcut]` / `URL=\\NAS\Archives\test.txt` |
   | `t4.lnk` | a Windows shortcut to `\\NAS\Archives\test.txt` |
   | `t5.txt` | plain text pointer (the fallback format) |
2. Record in the table below: upload accepted? synced by OneDrive to a Windows PC? **double-click opens the NAS file** (LAN)? any security prompt (Mark of the Web, Protected View)? behaviour from the SharePoint web UI, Teams, a Mac, a phone?
3. If `.url` does not work, switch `stub.type` to `txt` (or open an issue with your findings); the engine supports both.

| Test | Upload | OneDrive sync | Opens on LAN PC | Prompt | Web / Teams / Mac / mobile |
|---|---|---|---|---|---|
| `.url` file:// | ? | ? | ? | ? | ? |
| `.url` file://// | ? | ? | ? | ? | ? |
| `.url` UNC | ? | ? | ? | ? | ? |
| `.lnk` | ? | ? | ? | ? | ? |

## Phase 1 — `auth-check` and `audit` (read-only role)

Grant the app the **read** role on the test site (script, `-Role read`), set `mode: dry-run`, `SHARECELLAR_FORCE_DRY_RUN=1`.

```bash
sharecellar auth-check      # tenant, app roles, site + libraries reachable, quota
sharecellar audit --probe-labels 200
```

Pass criteria: token acquired; only `Sites.Selected`; the test site and library found; the audit report counts match what you see in SharePoint; label probe tells whether `retentionLabel` is readable.

## Phase 2 — `plan` and dry-run

```bash
sharecellar plan --all       # lists candidates; nothing is copied
sharecellar run              # dry-run: writes `detected` journal lines only
```

Pass criteria: the plan matches expectations (exclusions, pins, checked-out); `status` and the web UI agree; the journal verifies (`audit-verify`).

## Phase 3 — `copy` mode (pilot, still read-only on SharePoint)

Generate representative data on the **test site** (needs a write role on the *test site only*; the generator refuses other sites):

```bash
sharecellar testdata --site https://<tenant>.sharepoint.com/sites/<test-site> --library Documents --big-mb 300 --yes-write
```

It uploads files of various sizes with **backdated** modification dates, tricky names (accents in NFD, `#`, `%`, `&`, very long names, deep paths, empty file), a checked-out file and a large file. Then:

```bash
sharecellar run --mode copy
```

Pass criteria — the first three are the key unknowns:

- [ ] our locally computed quickXorHash **equals** the hash SharePoint reports, on every file (else `hash_mismatch` appears in the journal and nothing is deleted);
- [ ] the checked-out file is skipped (`skipped:checked_out`);
- [ ] a file with a Purview label (if you can create one) is skipped;
- [ ] files land at the root of the archive folder (same structure as SharePoint) with correct modification dates, and a metadata file under `.sharecellar/metadata/`;
- [ ] the 300 MB file downloads in ranges; kill the container mid-download (`docker kill`) and restart: it resumes and verifies.

**Rollback:** delete the archive folder. SharePoint was not modified.

## Phase 4 — `live`, test site only

1. Switch the Entra grant for **that site only** to `write`.
2. `mode: live`, `safety.allow_deletions: true`, `deletion_method: recycle_bin`, `max_deletions_per_run: 5`, remove `SHARECELLAR_FORCE_DRY_RUN`.
3. `sharecellar plan` → **review the exact list** → `sharecellar confirm-deletions <plan-id>` (or in the UI).
4. `sharecellar run`.

Pass criteria: file verified, deleted, **shortcut created and working**, journal complete; `sharecellar restore <ref>` puts back an identical file (hash) and removes the shortcut; interrupting a run loses nothing; then `deletion_method: permanent` and check that the **site quota really decreases** (and note whether a retention policy keeps it from dropping).

**Rollback:** recycle-bin deletes can be restored from SharePoint for ~93 days; otherwise `sharecellar restore` from the NAS.

## Phase 5 — work on the NAS and multi-site

1. Edit an archived file on the NAS: within minutes it must show as "Modified on the NAS" (*Catalog → Modified on the NAS*), then go back (manual: button; auto: after `settle_minutes`).
2. In *Settings*, add a second site (read-only), check the NAS path preview, save, and confirm the next run inventories it.
3. Open `logs/journal.log` on the share from a PC: the lines must be readable without any tool.

## Integration tests (optional, need a tenant)

```bash
SHARECELLAR_IT_CONFIG=/path/to/test-config.yaml pytest -m integration          # read-only checks
SHARECELLAR_IT_ALLOW_WRITE=1 SHARECELLAR_IT_CONFIG=... pytest -m integration   # also generates data + copy mode
```

They are skipped unless the variable is set and never touch a site that is not in that config file.
