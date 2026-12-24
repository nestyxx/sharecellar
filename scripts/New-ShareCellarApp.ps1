<#
.SYNOPSIS
  Crée l'inscription d'application Entra ID dont ShareCellar a besoin et lui donne accès aux seuls
  sites SharePoint choisis (Sites.Selected). En lecture seule par défaut.

.DESCRIPTION
  Quatre actions indépendantes, chacune demandant une connexion interactive avec le bon rôle d'administration :

    -Create      Crée l'application, un certificat auto-signé (fichiers PEM pour le conteneur), accorde la
                 permission d'application Sites.Selected (consentement administrateur) et écrit un extrait de config.
                 Nécessite : Administrateur d'application / Administrateur d'application cloud pour l'application,
                 Administrateur de rôle privilégié ou Administrateur général pour le consentement.
                 Avec -CertPath, rien n'est généré : le certificat public téléchargé depuis l'assistant web
                 de ShareCellar est déposé dans l'application, et la clé privée ne quitte pas le NAS.

    -GrantSite   Donne à l'application un rôle sur un ou plusieurs sites. Rôle par défaut : read.
                 Nécessite une identité autorisée à gérer les permissions de site (administrateur général ou
                 SharePoint ; le script demande l'étendue déléguée Sites.FullControl.All).

    -RevokeSite  Retire l'accès de l'application à un ou plusieurs sites.
    -ListSite    Affiche qui a un accès d'application au(x) site(s).

  SÉCURITÉ : -Role vaut « read » par défaut. Un accès en lecture seule rend techniquement impossible toute
  modification de SharePoint par ShareCellar, quelle que soit sa configuration. N'utilisez -Role write que
  lorsque vous êtes prêt pour le mode « live » (l'écriture est nécessaire pour supprimer les fichiers et
  créer les raccourcis).

.EXAMPLE
  ./New-ShareCellarApp.ps1 -Create -AppName "ShareCellar (test)"
  ./New-ShareCellarApp.ps1 -Create -CertPath ./sharecellar.cer   # certificat fabriqué par l'assistant web
  ./New-ShareCellarApp.ps1 -GrantSite -ClientId <id-application> -SiteUrl https://CONTOSO.sharepoint.com/sites/Test
  ./New-ShareCellarApp.ps1 -GrantSite -ClientId <id-application> -SiteUrl ... -Role write   # plus tard, pour le mode live

.NOTES
  Nécessite PowerShell 7.4+ et les modules Microsoft.Graph.Authentication et Microsoft.Graph.Applications
  (Install-Module Microsoft.Graph -Scope CurrentUser). Aucun secret n'est jamais affiché ; la clé privée
  est écrite dans un fichier lisible par vous seul.
#>
#Requires -Version 7.4
[CmdletBinding(SupportsShouldProcess, DefaultParameterSetName = 'Create')]
param(
  [Parameter(ParameterSetName = 'Create', Mandatory)] [switch] $Create,
  [Parameter(ParameterSetName = 'Create')] [string] $AppName = 'ShareCellar',
  [Parameter(ParameterSetName = 'Create')] [ValidateRange(1, 5)] [int] $CertYears = 2,
  [Parameter(ParameterSetName = 'Create')] [string] $OutDir = './sharecellar-entra-out',
  [Parameter(ParameterSetName = 'Create')] [string] $CertPath,   # certificat PUBLIC (PEM) de l'assistant web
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
  [securestring] $AccessToken,   # jeton Graph déjà obtenu (alternative à la connexion interactive)
  [switch] $UseDeviceCode   # connexion par code d'appareil (sessions sans navigateur, ou autre profil de navigateur)
)

$ErrorActionPreference = 'Stop'
$GraphAppId = '00000003-0000-0000-c000-000000000000'

function Connect-Graph([string[]] $Scopes) {
  if ($AccessToken) {
    Connect-MgGraph -AccessToken $AccessToken -NoWelcome | Out-Null
    $ctx = Get-MgContext
    Write-Host "Utilisation du jeton d'accès fourni (tenant $($ctx.TenantId))" -ForegroundColor Cyan
    return $ctx
  }
  $p = @{ Scopes = $Scopes; NoWelcome = $true }
  if ($TenantId) { $p.TenantId = $TenantId }
  if ($UseDeviceCode) { $p.UseDeviceCode = $true }
  Connect-MgGraph @p | Out-Null
  $ctx = Get-MgContext
  Write-Host "Connecté au tenant $($ctx.TenantId) en tant que $($ctx.Account)" -ForegroundColor Cyan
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
  if (-not $sitesRole) { throw "Rôle d'application Sites.Selected introuvable sur Microsoft Graph." }

  if ($CertPath) {
    # Public certificate made by the web assistant: the private key stays on the NAS.
    $cert = [System.Security.Cryptography.X509Certificates.X509Certificate2]::CreateFromPem((Get-Content -Raw -LiteralPath $CertPath))
  } else {
    # Self-signed certificate, 3072-bit RSA, exported as PEM for the container.
    $rsa = [System.Security.Cryptography.RSA]::Create(3072)
    $req = [System.Security.Cryptography.X509Certificates.CertificateRequest]::new(
      "CN=$AppName", $rsa, [System.Security.Cryptography.HashAlgorithmName]::SHA256,
      [System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
    $cert = $req.CreateSelfSigned([DateTimeOffset]::UtcNow.AddMinutes(-5), [DateTimeOffset]::UtcNow.AddYears($CertYears))
  }

  if ($PSCmdlet.ShouldProcess("tenant $($ctx.TenantId)", "Create app registration '$AppName' with Sites.Selected")) {
    $app = New-MgApplication -DisplayName $AppName -SignInAudience 'AzureADMyOrg' `
      -RequiredResourceAccess @(@{ ResourceAppId = $GraphAppId; ResourceAccess = @(@{ Id = $sitesRole.Id; Type = 'Role' }) }) `
      -KeyCredentials @(@{ Type = 'AsymmetricX509Cert'; Usage = 'Verify'; Key = $cert.RawData; DisplayName = "$AppName $(Get-Date -Format yyyy-MM-dd)" })
    $sp = New-MgServicePrincipal -AppId $app.AppId
    if (-not $SkipConsent) {
      New-MgServicePrincipalAppRoleAssignment -ServicePrincipalId $sp.Id -PrincipalId $sp.Id `
        -ResourceId $graphSp.Id -AppRoleId $sitesRole.Id | Out-Null
      Write-Host "Consentement administrateur accordé pour Sites.Selected (aucun site n'est encore accessible)." -ForegroundColor Green
    } else {
      Write-Host "Consentement ignoré : accordez-le dans Entra > Inscriptions d'applications > Autorisations de l'API." -ForegroundColor Yellow
    }

    if ($CertPath) {
      Write-Host "`nApplication créée : $AppName" -ForegroundColor Green
      Write-Host "À saisir dans l'assistant web (Paramètres > Connexion) :"
      Write-Host "  ID de l'annuaire (locataire) : $($ctx.TenantId)"
      Write-Host "  ID d'application (client)    : $($app.AppId)"
      Write-Host "Le certificat expire le $($cert.NotAfter.ToString('yyyy-MM-dd')) (empreinte $($cert.Thumbprint))."
      Write-Host "`nEnsuite : ./New-ShareCellarApp.ps1 -GrantSite -ClientId $($app.AppId) -SiteUrl <adresse du site>   (lecture seule par défaut)"
      return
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

    Write-Host "`nApplication créée : $AppName  (ID client $($app.AppId))" -ForegroundColor Green
    Write-Host "Fichiers dans $((Resolve-Path $OutDir).Path) : cert.pem, key.pem (privée - protégez-la), config.snippet.yaml"
    Write-Host "Le certificat expire le $($cert.NotAfter.ToString('yyyy-MM-dd')) - mettez un rappel dans votre agenda."
    Write-Host "`nEnsuite : ./New-ShareCellarApp.ps1 -GrantSite -ClientId $($app.AppId) -SiteUrl <adresse du site de test>   (lecture seule par défaut)"
  }
  return
}

# ------------------------------------------------------------------ Grant / Revoke / List
$null = Connect-Graph @('Sites.FullControl.All', 'Application.Read.All')
$displayName = 'ShareCellar'
if ($ClientId) {
  $sp = Get-MgServicePrincipal -Filter "appId eq '$ClientId'"
  if (-not $sp) { throw "Aucun principal de service trouvé pour l'ID client $ClientId dans ce tenant." }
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
    if ($existing) { Write-Host "Accès déjà accordé sur $url ($($existing.roles -join ',')). Retirez-le d'abord pour changer le rôle." -ForegroundColor Yellow; continue }
    if ($PSCmdlet.ShouldProcess($url, "Grant '$Role' to $displayName")) {
      $body = @{ roles = @($Role); grantedToIdentities = @(@{ application = @{ id = $ClientId; displayName = $displayName } }) } | ConvertTo-Json -Depth 5
      Invoke-MgGraphRequest -Method POST -Uri $permUri -Body $body -ContentType 'application/json' | Out-Null
      Write-Host "Rôle '$Role' accordé sur $url" -ForegroundColor Green
    }
  }
  if ($RevokeSite) {
    if (-not $existing) { Write-Host "Aucun accès à retirer sur $url" -ForegroundColor Yellow; continue }
    foreach ($e in $existing) {
      if ($PSCmdlet.ShouldProcess($url, "Revoke permission $($e.id)")) {
        Invoke-MgGraphRequest -Method DELETE -Uri "$permUri/$($e.id)" | Out-Null
        Write-Host "Accès retiré sur $url" -ForegroundColor Green
      }
    }
  }
}
