# Deploying on a Synology NAS (Container Manager)

*Version française : [fr/synology.md](fr/synology.md)*

Target platform: DSM 7.2, Container Manager, x86_64 (e.g. DS925+); arm64 models use the multi-arch image. (First on-NAS validation is part of the test protocol in [testing.md](testing.md).)

## 1. Folders

Create (File Station):

```
/volume1/docker/sharecellar/config     config.yaml, cert.pem, key.pem   (read-only for the container)
/volume1/docker/sharecellar/data       state.db, session key, reports/, settings.yaml (written by the web UI)
/volume1/archives                      the cellar — shared folder exposed over SMB as \\NAS\archives;
                                       your files at its root, plus logs/ (readable logs) and .sharecellar/ (hidden)
```

Give the **service user** that will run the container read/write on `data` and `Archives`, and read on `config`. Find its ids over SSH: `id <user>` → use them as `user: "uid:gid"` in the compose file.

**Back up `data/` and the archive (the logs and metadata are inside the archive)** (Hyper Backup, snapshots). The archive becomes the only copy of the files once deleted from SharePoint.

## 2. Configuration

Copy `config.example.yaml` to `config/config.yaml`; set tenant/client ids, certificate paths, `destination.unc_prefix` (the SMB path users see, e.g. `\\NAS\Archives\SharePoint`), the site and its libraries. Keep `mode: dry-run`.
`chmod 600 config/key.pem`.

Once the container runs, **sites, retention, schedule and shortcut path can be managed from the web interface** (*Settings*); see [layout-and-logs.md](layout-and-logs.md). Mode and safety stay in `config.yaml`.

## 3. Compose project

Container Manager → **Project → Create** → paste `docker-compose.example.yml`, adapt the three host paths and `user:`. Keep `SHARECELLAR_FORCE_DRY_RUN: "1"` while testing (it overrides `mode: live`).

The image comes from `ghcr.io/nestyxx/sharecellar` (see [updates.md](updates.md) for automatic updates and
version pinning). No registry access? Build locally over SSH: `docker build -t sharecellar:local .`

## 4. First commands

```bash
docker exec -it sharecellar sharecellar auth-check
docker exec -it sharecellar sharecellar audit            # read-only report → data/reports/
docker exec -it sharecellar sharecellar user add admin   # web UI account (no default password)
docker logs sharecellar | grep "setup token"              # alternative: first-run token in the UI
```

Open `http://<nas-ip>:8080` from the LAN. The logs are plain text in `\\NAS\archives\logs\` (open `journal.log`). The UI refuses non-private source addresses. **Never publish the port on the Internet or through the Synology reverse proxy without HTTPS and extra authentication** — and set `web.secure_cookies: true` behind HTTPS.

## 5. SMB access for shortcuts

Users need read access on `\\NAS\Archives` (DSM user/group permissions). The shortcuts open `file://NAS/Archives/…`. Prefer the NAS **host name** (DNS/DHCP reservation) over an IP, and test from a domain-joined and a non-domain PC.

## 6. Going further

Follow [testing.md](testing.md): `dry-run` → `copy` → `live`. Before `live`, change the Entra grant to `write` on the test site only, remove `SHARECELLAR_FORCE_DRY_RUN`, set `mode: live` and `safety.allow_deletions: true`, run `plan`, review it, then `confirm-deletions`.

## Rollback

| Step | How to undo |
|---|---|
| `copy` mode | Delete the files under the archive folder. SharePoint was never touched. |
| Deleted with `deletion_method: recycle_bin` | Restore from the SharePoint recycle bin (≈ 93 days). |
| Deleted with `permanent` | `sharecellar restore <ref>` from the NAS copy (hash-verified). |
| Whole deployment | `sharecellar stop`, `revoke-deletions`, revoke the Entra grant. |
