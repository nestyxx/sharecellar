# Entra ID app setup (step by step)

ShareCellar authenticates as an **application** (no user), with the **`Sites.Selected`** permission: it can only touch the sites you explicitly grant. Use a **certificate** rather than a secret.

> During tests, grant the **`read`** role. A read-only grant makes it technically impossible for ShareCellar to modify SharePoint, whatever its configuration says.

## Option A — script (recommended)

Requirements: PowerShell 7.4+, `Install-Module Microsoft.Graph -Scope CurrentUser`.

```powershell
# 1. Create the app + certificate (you sign in interactively; needs Application Administrator,
#    and Privileged Role Administrator / Global Administrator to grant consent)
./scripts/New-ShareCellarApp.ps1 -Create -AppName "ShareCellar (test)"
#    -> ./sharecellar-entra-out/{cert.pem,key.pem,config.snippet.yaml}   (git-ignored)

# 2. Give it READ access to ONE test site
./scripts/New-ShareCellarApp.ps1 -GrantSite -ClientId <client-id> `
  -SiteUrl https://<tenant>.sharepoint.com/sites/<test-site>

# 3. Check who has access
./scripts/New-ShareCellarApp.ps1 -ListSite -SiteUrl https://<tenant>.sharepoint.com/sites/<test-site>
```

Add `-WhatIf` to any command to preview. Later, for live mode on that site:
`-GrantSite -Role write` (revoke first with `-RevokeSite`; the role cannot be edited in place by this script).

## Option B — portal (textual walkthrough)

1. **Entra admin center → Identity → Applications → App registrations → New registration.** Name `ShareCellar`, *Accounts in this organizational directory only*. No redirect URI. Register. Note **Application (client) ID** and **Directory (tenant) ID**.
2. **Certificates & secrets → Certificates → Upload certificate.** Create a key pair first:
   ```bash
   openssl req -x509 -newkey rsa:3072 -nodes -keyout key.pem -out cert.pem -days 730 -subj "/CN=ShareCellar"
   ```
   Upload `cert.pem`. Keep `key.pem` private (it goes to the NAS `/config` folder, mode 600).
3. **API permissions → Add a permission → Microsoft Graph → Application permissions → `Sites.Selected`.** Then **Grant admin consent for <tenant>**.
4. Grant the app a role **on the site** (the portal cannot do this; use Graph — any identity allowed to manage site permissions):
   ```http
   POST https://graph.microsoft.com/v1.0/sites/{site-id}/permissions
   {"roles": ["read"],
    "grantedToIdentities": [{"application": {"id": "<client-id>", "displayName": "ShareCellar"}}]}
   ```
   `{site-id}` from `GET /v1.0/sites/<tenant>.sharepoint.com:/sites/<name>`.

## Then

Put `tenant_id`, `client_id` and the certificate paths in `config.yaml` and run `sharecellar auth-check`. It prints the tenant, the app, the application roles in the token, and for each configured site whether it is reachable and which libraries exist.

## Security notes

- `Sites.Selected` = least privilege. `auth-check` warns if broad `Sites.*.All` roles are present.
- The certificate expires (default 2 years): note the date. Rotate by uploading a new certificate, then replacing the PEM files.
- Never put the private key, a secret or a tenant id in git. The repository ships a secret scanner (`scripts/check_secrets.py`) and a pre-commit hook.
- Revoke at any time: `-RevokeSite`, or delete the app registration.
