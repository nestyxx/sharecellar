# Updates: automatic, pinned, rollback

## How a release reaches the NAS

```
git tag vX.Y.Z  ──▶  GitHub Actions builds the image (amd64 + arm64)  ──▶  ghcr.io/nestyxx/sharecellar:{X.Y.Z, X.Y, latest}
                                                                              │
                                  Watchtower (03:30, opt-in label) pulls the new image and recreates the container
                                  Diun (optional) sends a notification when a new tag appears
```

Nothing changes on a NAS until a **release tag** is published: pushes to `main` never reach the image
`latest`. The persisted state (SQLite) and the journal sit on volumes, so an update loses nothing, and the
"first deletion confirmation" is stored in the database: a new version cannot start deleting by itself.

## Turn automatic updates on

1. In your ShareCellar compose project, keep the label `com.centurylinklabs.watchtower.enable: "true"`
   (present in `docker-compose.example.yml`).
2. Deploy `docker-compose.autoupdate.yml` as its own project (Container Manager / Dockge):
   Watchtower only touches containers that carry that label, once a night (03:30 by default).
3. Check it: `docker logs watchtower` and the journal event `service_started` (it records the version).

Security note: Watchtower mounts the Docker socket, which is root-equivalent on the host. It is pinned to a
version, runs read-only with all capabilities dropped, has no published port. Do not expose it.

## Pin a version (recommended for production sites)

Use a version tag instead of `latest`, and update it by hand during your maintenance window:

```yaml
image: ghcr.io/nestyxx/sharecellar:0.1        # follows 0.1.x only
```

Watchtower still updates within that tag (a new `0.1.x`), never across minor versions.

## Push a fix quickly ("something broke")

```bash
git tag v0.1.1 && git push origin v0.1.1      # CI builds and publishes the image
```

Every NAS with the opt-in label picks it up at its next 03:30, or immediately:

```bash
docker compose pull && docker compose up -d                       # on the NAS
docker exec watchtower /watchtower --run-once --label-enable      # or force Watchtower now
```

## Roll back

```bash
# in the compose file, pin the previous good tag, then:
docker compose up -d
```

If you run Watchtower, pin the tag (`:0.1.0`) so it does not climb back to `latest`.

## What the journal shows

Each start writes `event:service_started` with the version, the mode and whether deletions are allowed, so an
update (or an unexpected restart) is always visible in the history.
