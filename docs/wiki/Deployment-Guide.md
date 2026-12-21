# Deployment guide — ShareCellar on a customer's NAS

*For technicians. Version française : [Guide de déploiement](Guide-Deploiement). Reference docs in the repository: `docs/entra-setup.md`, `docs/synology.md`, `docs/testing.md`.*

> Guiding rule: **nothing is deleted from SharePoint until the read-only phases are validated**, and never on a site the customer has not explicitly designated.

## 0. Customer checklist

- [ ] Is the quota / file-count overrun real? (SharePoint admin center → Active sites.)
- [ ] **Retention policies, Purview labels, legal holds**: any? If so, **exclude** those sites (legal holds are invisible to the API).
- [ ] NAS: Synology DSM 7.2+, Container Manager, free space, **backups** (Hyper Backup / snapshots): the archive becomes the only copy.
- [ ] Who may read archived files? Plan SMB groups/permissions (they replace SharePoint permissions).
- [ ] Clients: Windows on the LAN or VPN to open shortcuts. Mac, mobile and web will not work for archived files.
- [ ] Written agreement: target sites, retention period, folders never to archive.

## 1. Create the Entra app (~15 min)

Roles: Cloud Application Administrator + Privileged Role Administrator (or Global Administrator) for consent.

```powershell
./scripts/New-ShareCellarApp.ps1 -Create -AppName "ShareCellar - <customer>"
./scripts/New-ShareCellarApp.ps1 -GrantSite -ClientId <client-id> -SiteUrl https://<tenant>.sharepoint.com/sites/<test-site>   # read-only
```

Outputs `cert.pem`, `key.pem` and a config snippet in `sharecellar-entra-out/` (git-ignored). **Never email the private key**; copy it straight to the NAS `config/` folder (`chmod 600`). Put the certificate expiry (2 years) in the maintenance calendar. Manual equivalent: `docs/entra-setup.md`.

## 2. Prepare the NAS

Folders `docker/sharecellar/{config,data}` and a shared archive folder (e.g. `\\NAS\Archives`). A service user with read/write on `data` and `Archives`; note its `uid:gid` (`id <user>` over SSH). See `docs/synology.md`.

## 3. Deploy

1. Copy `config.example.yaml` to `config/config.yaml`: ids, certificate paths, `destination.unc_prefix`, site and libraries, retention, exclusions. **Mode `dry-run`.**
2. Container Manager → Project → paste `docker-compose.example.yml`, adapt paths and `user:`. Keep `SHARECELLAR_FORCE_DRY_RUN: "1"`.
3. Verify: `docker exec -it sharecellar sharecellar auth-check`, then `… user add admin`.

## 4. Quantify the benefit (read-only)

`docker exec -it sharecellar sharecellar audit --probe-labels 200` → HTML + CSV in `data/reports/`: volume by age bucket (>1, 2, 3, 5 years), by library, top folders, large files, problem files, estimated saving.

## 5. Validate in phases (see `docs/testing.md`)

| Phase | Action | Pass criteria |
|---|---|---|
| 0 | Test `.url` shortcuts on the test site | Double-click works on a LAN PC; result documented |
| 1 | `auth-check`, `audit` | Only `Sites.Selected`; numbers match |
| 2 | `plan`, `run` (dry-run) | List as expected; exclusions and pins honoured |
| 3 | `run --mode copy` | **Local hash = SharePoint hash**; resumes after `docker kill` |
| 4 | `live` **on the test site only** | File deleted, shortcut works, `restore` identical, quota drops |

**Pin before going live** (web UI → Explorer): working folders, templates, legally retained folders.

## 6. Production, site by site, with the customer's sign-off

1. Grant **`write`** on that site only (`-RevokeSite`, then `-GrantSite -Role write`).
2. `config.yaml`: `mode: live`, `safety.allow_deletions: true`, a modest `max_deletions_per_run` (e.g. 50), `deletion_method: recycle_bin` for the first month; remove `SHARECELLAR_FORCE_DRY_RUN`.
3. `sharecellar plan` → review the list **with the customer** → `sharecellar confirm-deletions <id>` (or in the UI, with password).
4. Watch the first night run (journal, `sharecellar status`); test a shortcut from a customer PC.
5. Raise caps progressively.

## 7. Operations

Monitoring: `sharecellar status`, the Journal page, `audit-verify`. Emergency stop: `sharecellar stop` / UI button, `resume`. Updates: pull the new image tag and restart (SQLite state is kept). Backups: `data/` and the archive folder. Certificate: renew before expiry (new cert in the Entra app, replace the PEMs, restart). Offboarding: `-RevokeSite`, delete the app, restore archived files if requested; the journal stays with the customer.

## 8. Quick troubleshooting

| Symptom | Lead |
|---|---|
| `auth-check` authentication failure | Admin consent missing; expired certificate; wrong `client_id` |
| Site found but library not | Exact library name (the available ones are listed) |
| Everything `skipped:retention_label_unreadable` | Label not readable with these permissions: see `safety.on_label_unreadable`, check `Sites.Selected` support |
| 429/503 errors | Normal throttling; the service retries with `Retry-After`. Lower the frequency if persistent |
| Shortcut will not open | PC off LAN/VPN, NAS host name unresolved, missing SMB permission |
| Quota does not drop | A retention policy keeps deleted content; `deletion_method: recycle_bin` (deferred emptying) |
