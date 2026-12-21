# Architecture and decisions

*Version française : [fr/architecture.md](fr/architecture.md)*

## Stack: Python 3.12 + FastAPI + httpx + SQLite

| Criterion | Decision |
|---|---|
| Maintainability / contributions | Python is the most approachable language for the sysadmins and MSPs who will tweak this. One code base for engine, API and UI. |
| Performance on a small NAS | The work is network- and disk-bound, not CPU-bound. Streaming `httpx`, ranged downloads and a block-folding quickXorHash (big-int XOR, ~C speed) are enough. |
| Image size | `python:3.12-slim` + a few wheels ≈ 150 MB. Larger than a Go binary, irrelevant for a NAS. Multi-arch (amd64 + arm64) via buildx. |
| State | SQLite in WAL mode with `synchronous=FULL`: every state transition is durable before the next side effect. |
| Front end | Vanilla JS single page, no build step, no CDN, strict CSP. Untrusted text (file names) only through `textContent`. The REST API is separate from the engine, so the UI can be replaced. |
| Graph access | Direct Microsoft Graph with MSAL (certificate or secret). No rclone: we need delta, ETags, `If-Match`, retention labels, permanent delete. |

## Modules

```
sharecellar/
  config.py       YAML → pydantic (readable errors)           graph/api.py     the Graph surface the engine uses
  db.py           SQLite schema                                graph/client.py  real HTTP (retry, read-only guard, ranged reads)
  auditlog.py     append-only, hash-chained journal            graph/auth.py    Entra client credentials
  quickxorhash.py streaming QuickXorHash                       testing/         in-memory FakeGraph + demo
  engine/inventory.py  delta crawl → local inventory           service.py       scheduler, job queue, run lock
  engine/planner.py    rules, pins, candidates, plan           web/             REST API + static UI
  engine/archiver.py   per-file state machine                  cli.py           commands
  engine/restore.py    verified restore
```

## Per-file state machine

```
detected → downloading → verified → stored → deleted → archived
              │             │         │         └─ stub missing? re-created on resume
              │             │         └─ copy mode / deletions unconfirmed: stays here, copy kept
              └ hash mismatch → back to detected (temp file discarded, nothing deleted)
skipped (reason, re-checked after 7 days or when the file changes) · failed (after 5 attempts)
```

Each arrow is committed to SQLite *before* the next side effect and every step is idempotent, so killing the process anywhere and starting again continues. The test-suite simulates crashes mid-download, between delete and shortcut, and between move and sidecar.

## Where the original prompt's assumptions were refined

1. **Delta cannot filter by age.** Delta reports *changes*; a file that simply ages never reappears. So the first delta crawl builds a full inventory, later crawls keep it current, and eligibility (`lastModifiedDateTime` older than the retention) is computed locally on every run.
2. **Delta omits `parentReference.path`.** Paths are rebuilt from parent ids (recursive SQL) after each crawl.
3. **Purview.** Retention labels can be read per item (`/retentionLabel`); legal holds (eDiscovery) are not exposed by Graph. Unreadable label ⇒ skip by default.
4. **Recycle bin.** `permanentDelete` skips the recycle bin but a retention policy may still keep a hidden copy (Preservation Hold Library) that counts against quota. To be measured on a real tenant.
5. **Order of operations.** As specified: delete, then shortcut. The shortcut is re-created on resume if the process died between the two. The delete is conditional on the ETag we copied.
6. **`copy` mode** was added between `dry-run` and `live`: copy + verify to the NAS while SharePoint is never written (the client is read-only). It lets you validate with real data before trusting deletions.

## Graph facts the code relies on (verify on a real tenant)

| Fact | Where used | Status |
|---|---|---|
| `quickXorHash` present in `file.hashes` for SharePoint files | verification | **confirmed** on a real tenant: our value equals SharePoint's |
| Delta returns `eTag`, `lastModifiedDateTime`, `file.hashes`, `parentReference.id` | inventory | per docs |
| `publication.level = checkout` for checked-out files | exclusion | **confirmed**, but Graph returns it only with an explicit `$select=id,publication` (delta and plain GET omit it) — the code asks for it and re-checks right before deleting |
| `GET …/retentionLabel` readable with `Sites.Selected` | exclusion | to confirm |
| `POST …/permanentDelete` allowed with `write` role | deletion | **confirmed**; the quota drops immediately and the recycle bin stays empty |
| `.url` files accepted and synced in a library | stubs | to confirm (phase 0) |
