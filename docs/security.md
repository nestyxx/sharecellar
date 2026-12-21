# Security model

*Version française : [fr/security.md](fr/security.md)*

## What ShareCellar can do, and how it is contained

| Risk | Control |
|---|---|
| Wrong site touched | Only sites and libraries listed in `config.yaml`; Entra `Sites.Selected` limits the app to granted sites; `auth-check` warns about broad `Sites.*.All` roles |
| Accidental deletion | Default `dry-run`; the HTTP client rejects non-GET calls unless `live` + `allow_deletions`; first-deletion gate with plan review and password; `max_deletions_per_run`; kill switch; error-rate breaker |
| Deleting an unverified copy | Size + quickXorHash must match; conditional `If-Match` delete |
| Corrupt archive on restore | The archived file is re-hashed before upload; the uploaded file's hash is checked before the shortcut is removed |
| Secrets in logs | Tokens and secrets are never logged; Graph error text is truncated; secrets can only come from files/env, never from YAML |
| Journal tampering | Hash-chained audit journal, `audit-verify`; never rotated or purged by the tool |
| Settings changed from the web UI | Only sites, default retention, schedule, NAS-edit behaviour and shortcut path; mode, deletion safety, authentication and paths are read from `config.yaml` (mounted read-only) and cannot be changed from the interface. Every change is written to the journal |
| Web UI abuse | LAN-only gate (403 outside private networks), mandatory local accounts (scrypt), no default password, first-run token printed only in the container log, signed HttpOnly SameSite=Strict cookies + CSRF header, login throttling, strict CSP, no `innerHTML` for untrusted text |
| Container | Non-root, read-only root filesystem, `no-new-privileges`, all capabilities dropped (see compose example) |

## Residual risks

- The NAS becomes the only copy of archived files: **back it up** (snapshots + Hyper Backup).
- Anyone with write access to the archive's `logs/` folder can alter the journal (the chain makes it *detectable*, not impossible).
- Shortcuts use SMB: protect the share with proper NAS permissions; they are your new access control.
- Legal holds are invisible to Graph: do not point ShareCellar at sites under legal hold.

Report vulnerabilities as described in [SECURITY.md](../SECURITY.md).
