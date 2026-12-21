<#
.SYNOPSIS
  Creates the Entra ID app registration ShareCellar needs and grants it access to chosen SharePoint
  sites only (Sites.Selected). Read-only by default.

.DESCRIPTION
  Three independent actions, each needing an interactive sign-in with the right admin role:

    -Create      Create the app, a self-signed certificate (PEM files for the container), grant the
                 Sites.Selected application permission (admin consent) and write a config snippet.
                 Needs: Application Administrator / Cloud Application Administrator for the app,
                 Privileged Role Administrator or Global Administrator for the consent.

    -GrantSite   Give the app a role on specific site(s). Default role: read.
                 Needs a signed-in identity allowed to manage site permissions (Global/SharePoint
                 administrator; the script requests the Sites.FullControl.All delegated scope).

    -RevokeSite  Remove the app's access from specific site(s).
    -ListSite    Show who has app-level access to the site(s).

  SAFETY: -Role defaults to 'read'. A read-only grant makes it technically impossible for
  ShareCellar to modify SharePoint, whatever its configuration says. Use -Role write only when you
  are ready for 'live' mode (writing is required to delete files and create shortcuts).

.EXAMPLE
  ./New-ShareCellarApp.ps1 -Create -AppName "ShareCellar (test)"
  ./New-ShareCellarApp.ps1 -GrantSite -ClientId <app-id> -SiteUrl https://CONTOSO.sharepoint.com/sites/Test
  ./New-ShareCellarApp.ps1 -GrantSite -ClientId <app-id> -SiteUrl ... -Role write   # later, for live mode

.NOTES
  Requires PowerShell 7.4+ and the Microsoft.Graph.Authentication and Microsoft.Graph.Applications
  modules (Install-Module Microsoft.Graph -Scope CurrentUser). No secret is ever printed; the private
  key is written to a file readable only by you.
#>
#Requires -Version 7.4
[CmdletBinding(SupportsShouldProcess, DefaultParameterSetName = 'Create')]
param(
  [Parameter(ParameterSetName = 'Create', Mandatory)] [switch] $Create,
  [Parameter(ParameterSetName = 'Create')] [string] $AppName = 'ShareCellar',
  [Parameter(ParameterSetName = 'Create')] [ValidateRange(1, 5)] [int] $CertYears = 2,
  [Parameter(ParameterSetName = 'Create')] [string] $OutDir = './sharecellar-entra-out',
  [Parameter(ParameterSetName = 'Create')] [switch] $SkipConsent,

  [Parameter(ParameterSetName = 'Grant', Mandatory)] [switch] $GrantSite,
  [Parameter(ParameterSetName = 'Revoke', Mandatory)] [switch] $RevokeSite,
  [Parameter(ParameterSetName = 'List', Mandatory)] [switch] $ListSite,
  [Parameter(ParameterSetName = 'Grant', Mandatory)]
  [Parameter(ParameterSetName = 'Revoke', Mandatory)]
  [Parameter(ParameterSetName = 'List')] [string] $ClientId,
  [Parameter(ParameterSetName = 'Grant', Mandatory)]
  [Parameter(ParameterSetName = 'Revoke', Mandatory)]
  [Parameter(ParameterSetName = 'List', Mandatory)] [string[]] $SiteUrl,
  [Parameter(ParameterSetName = 'Grant')] [ValidateSet('read', 'write')] [string] $Role = 'read',
  [string] $TenantId,
  [securestring] $AccessToken,   # pre-obtained Graph token (alternative to interactive sign-in)
  [switch] $UseDeviceCode   # sign in with a device code (headless sessions, or another browser profile)
)

$ErrorActionPreference = 'Stop'
$GraphAppId = '00000003-0000-0000-c000-000000000000'

function Connect-Graph([string[]] $Scopes) {
  if ($AccessToken) {
    Connect-MgGraph -AccessToken $AccessToken -NoWelcome | Out-Null
    $ctx = Get-MgContext
    Write-Host "Using the supplied access token (tenant $($ctx.TenantId))" -ForegroundColor Cyan
    return $ctx
  }
  $p = @{ Scopes = $Scopes; NoWelcome = $true }
  if ($TenantId) { $p.TenantId = $TenantId }
  if ($UseDeviceCode) { $p.UseDeviceCode = $true }
  Connect-MgGraph @p | Out-Null
  $ctx = Get-MgContext
  Write-Host "Signed in to tenant $($ctx.TenantId) as $($ctx.Account)" -ForegroundColor Cyan
  return $ctx
}

function Protect-File([string] $Path) {
  if ($IsWindows) {
    $acl = Get-Acl $Path
    $acl.SetAccessRuleProtection($true, $false)
    $rule = [System.Security.AccessControl.FileSystemAccessRule]::new(
      [System.Security.Principal.WindowsIdentity]::GetCurrent().Name, 'FullControl', 'Allow')
    $acl.SetAccessRule($rule); Set-Acl $Path $acl
  } else { chmod 600 $Path }
}

function Resolve-Site([string] $Url) {
  $u = [uri]$Url
  $site = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/sites/$($u.Host):$($u.AbsolutePath.TrimEnd('/'))"
  [pscustomobject]@{ Id = $site.id; Name = $site.displayName; Url = $Url }
}

# ----------------------------------------------------------------------------- Create
if ($Create) {
  $ctx = Connect-Graph @('Application.ReadWrite.All', 'AppRoleAssignment.ReadWrite.All')
  $graphSp = Get-MgServicePrincipal -Filter "appId eq '$GraphAppId'"
  $sitesRole = $graphSp.AppRoles | Where-Object { $_.Value -eq 'Sites.Selected' -and $_.AllowedMemberTypes -contains 'Application' }
  if (-not $sitesRole) { throw 'Could not find the Sites.Selected application role on Microsoft Graph.' }

  # Self-signed certificate, 3072-bit RSA, exported as PEM for the container.
  $rsa = [System.Security.Cryptography.RSA]::Create(3072)
  $req = [System.Security.Cryptography.X509Certificates.CertificateRequest]::new(
    "CN=$AppName", $rsa, [System.Security.Cryptography.HashAlgorithmName]::SHA256,
    [System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
  $cert = $req.CreateSelfSigned([DateTimeOffset]::UtcNow.AddMinutes(-5), [DateTimeOffset]::UtcNow.AddYears($CertYears))

  if ($PSCmdlet.ShouldProcess("tenant $($ctx.TenantId)", "Create app registration '$AppName' with Sites.Selected")) {
    $app = New-MgApplication -DisplayName $AppName -SignInAudience 'AzureADMyOrg' `
      -RequiredResourceAccess @(@{ ResourceAppId = $GraphAppId; ResourceAccess = @(@{ Id = $sitesRole.Id; Type = 'Role' }) }) `
      -KeyCredentials @(@{ Type = 'AsymmetricX509Cert'; Usage = 'Verify'; Key = $cert.RawData; DisplayName = "$AppName $(Get-Date -Format yyyy-MM-dd)" })
    $sp = New-MgServicePrincipal -AppId $app.AppId
    if (-not $SkipConsent) {
      New-MgServicePrincipalAppRoleAssignment -ServicePrincipalId $sp.Id -PrincipalId $sp.Id `
        -ResourceId $graphSp.Id -AppRoleId $sitesRole.Id | Out-Null
      Write-Host 'Admin consent granted for Sites.Selected (no site is accessible yet).' -ForegroundColor Green
    } else {
      Write-Host 'Consent skipped: grant it in Entra > App registrations > API permissions.' -ForegroundColor Yellow
    }

    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    $certPath = Join-Path $OutDir 'cert.pem'; $keyPath = Join-Path $OutDir 'key.pem'
    Set-Content -Path $certPath -Value $cert.ExportCertificatePem() -NoNewline
    Set-Content -Path $keyPath -Value $rsa.ExportPkcs8PrivateKeyPem() -NoNewline
    Protect-File $keyPath
    @"
# Paste into config.yaml (generated $(Get-Date -Format s)). Copy cert.pem and key.pem to the NAS /config folder.
tenant_id: "$($ctx.TenantId)"
client_id: "$($app.AppId)"
auth:
  type: certificate
  cert_path: /config/cert.pem
  key_path: /config/key.pem
"@ | Set-Content -Path (Join-Path $OutDir 'config.snippet.yaml')

    Write-Host "`nApp created: $AppName  (client id $($app.AppId))" -ForegroundColor Green
    Write-Host "Files in $((Resolve-Path $OutDir).Path): cert.pem, key.pem (private - protect it), config.snippet.yaml"
    Write-Host "Certificate expires $($cert.NotAfter.ToString('yyyy-MM-dd')) - put a reminder in your calendar."
    Write-Host "`nNext: ./New-ShareCellarApp.ps1 -GrantSite -ClientId $($app.AppId) -SiteUrl <test site URL>   (read-only by default)"
  }
  return
}

# ------------------------------------------------------------------ Grant / Revoke / List
$null = Connect-Graph @('Sites.FullControl.All', 'Application.Read.All')
$displayName = 'ShareCellar'
if ($ClientId) {
  $sp = Get-MgServicePrincipal -Filter "appId eq '$ClientId'"
  if (-not $sp) { throw "No service principal found for client id $ClientId in this tenant." }
  $displayName = $sp.DisplayName
}

foreach ($url in $SiteUrl) {
  $site = Resolve-Site $url
  $permUri = "https://graph.microsoft.com/v1.0/sites/$($site.Id)/permissions"
  $existing = (Invoke-MgGraphRequest -Method GET -Uri $permUri).value |
    Where-Object { $_.grantedToIdentitiesV2.application.id -contains $ClientId -or $_.grantedToIdentities.application.id -contains $ClientId }

  if ($ListSite) {
    Write-Host "Site '$($site.Name)' ($url):" -ForegroundColor Cyan
    foreach ($p in (Invoke-MgGraphRequest -Method GET -Uri $permUri).value) {
      $who = ($p.grantedToIdentitiesV2.application | ForEach-Object { "$($_.displayName) [$($_.id)]" }) -join ', '
      Write-Host ("  {0,-14} {1}" -f ($p.roles -join ','), $who)
    }
    continue
  }
  if ($GrantSite) {
    if ($existing) { Write-Host "Already has access on $url ($($existing.roles -join ',')). Revoke first to change the role." -ForegroundColor Yellow; continue }
    if ($PSCmdlet.ShouldProcess($url, "Grant '$Role' to $displayName")) {
      $body = @{ roles = @($Role); grantedToIdentities = @(@{ application = @{ id = $ClientId; displayName = $displayName } }) } | ConvertTo-Json -Depth 5
      Invoke-MgGraphRequest -Method POST -Uri $permUri -Body $body -ContentType 'application/json' | Out-Null
      Write-Host "Granted '$Role' on $url" -ForegroundColor Green
    }
  }
  if ($RevokeSite) {
    if (-not $existing) { Write-Host "No access to revoke on $url" -ForegroundColor Yellow; continue }
    foreach ($e in $existing) {
      if ($PSCmdlet.ShouldProcess($url, "Revoke permission $($e.id)")) {
        Invoke-MgGraphRequest -Method DELETE -Uri "$permUri/$($e.id)" | Out-Null
        Write-Host "Revoked access on $url" -ForegroundColor Green
      }
    }
  }
}
