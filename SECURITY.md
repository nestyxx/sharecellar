# Security policy

*Version française : [SECURITY.fr.md](SECURITY.fr.md)*

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub's private vulnerability reporting (Security tab → *Report a vulnerability*) on this repository. Include the version, a description, and steps to reproduce. You will get an acknowledgement within a few days.

## Scope

Particularly interesting: bypass of the read-only / deletion gates, deleting data without a verified copy, path traversal in the archive or the static file server, authentication or LAN-gate bypass in the web UI, secrets appearing in logs, journal tampering that `audit-verify` fails to detect.

## Supported versions

Pre-1.0: only the latest release receives fixes.

## Hardening reminders for operators

Run behind the LAN only, never expose port 8080 to the Internet, use a certificate (not a secret) for Entra, grant `Sites.Selected` on the minimum set of sites, keep the NAS archive and `data/` backed up. See [docs/security.md](docs/security.md).
