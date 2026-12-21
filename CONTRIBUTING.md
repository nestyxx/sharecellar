# Contributing

*Version française : [CONTRIBUTING.fr.md](CONTRIBUTING.fr.md)*

Thanks for helping. All code, comments, commit messages and technical docs are in **English** (user-facing documentation also exists in French: [docs/fr/](docs/fr/)).

## Setup

```bash
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
git config core.hooksPath .githooks              # secret scan on every commit
pytest && ruff check src tests && ruff format --check src tests
sharecellar demo                                  # run the UI against a fake SharePoint
```

## Ground rules

- **Safety first.** Anything that writes to SharePoint must go through the read-only guard in `GraphClient` and the gates in `Archiver` (mode, `allow_deletions`, confirmation). Add a test that proves a failure path deletes nothing.
- **No secrets, tenant ids, customer names or real hostnames** in code, tests, docs, logs or git history. Use `contoso`, `0000…` placeholders. The pre-commit hook and CI enforce this.
- Engine code must stay idempotent and resumable: persist a state change *before* the next side effect and add a crash-recovery test (see `tests/test_engine.py`, the `Crash` helper).
- UI text for untrusted data (file names) must use `textContent`; no `innerHTML`.
- Keep the REST API independent from the engine so the front end can be replaced.
- New user-facing strings need both French and English.

## Pull requests

Small, focused commits with clear messages. Include tests; update docs and `CHANGELOG.md`. CI must be green (tests on 3.11–3.13, lint, format, secret scan, multi-arch image build).

## Real-tenant testing

Use a dedicated test site and follow [docs/testing.md](docs/testing.md). Never point the tool at a production site to reproduce a bug; share the audit journal lines (they contain no secrets) instead.
