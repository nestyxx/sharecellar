# Application Entra ID, pas à pas

ShareCellar s'authentifie comme une **application** (sans utilisateur), avec la permission **`Sites.Selected`** : il ne peut toucher que les sites que vous lui accordez explicitement. Utilisez un **certificat** plutôt qu'un secret.

> Pendant les tests, accordez le rôle **`read`**. Un droit en lecture seule rend techniquement impossible à ShareCellar de modifier SharePoint, quelle que soit sa configuration.

## Avec l'assistant web (le plus simple)

Laissez `tenant_id`, `client_id` et `auth` en commentaire dans `config.yaml`, démarrez le conteneur, créez le compte avec le jeton du journal : l'interface ouvre *Paramètres → Connexion*.

1. **Générer le certificat.** La clé privée est fabriquée sur le NAS (`/data/identity/`) et n'en sort pas ; seule la partie publique se télécharge (`sharecellar.cer`).
2. **Dans Entra**, créez l'application, chargez ce certificat, accordez `Sites.Selected` et l'accès aux sites : à la main (option B ci-dessous, étapes 1 à 4, sans créer de clé avec `openssl`) ou avec le script, qui utilise alors votre certificat :
   ```powershell
   ./scripts/New-ShareCellarApp.ps1 -Create -CertPath ./sharecellar.cer
   ```
   Vérifiez que l'empreinte affichée par Entra est celle écrite dans le journal du conteneur (`docker logs sharecellar`).
3. **Saisissez l'ID de l'annuaire et l'ID d'application**, puis *Tester et activer*. Rien n'est enregistré tant que Microsoft n'a pas délivré de jeton. Le chargement d'un certificat met parfois quelques minutes à être pris en compte.

Ensuite le tenant et l'application sont **verrouillés**. Pour en changer : `docker exec -it sharecellar sharecellar identity reset --yes`, redémarrez le conteneur et recommencez (`identity show` affiche la connexion en place).

**Renouveler le certificat** : *Paramètres → Connexion → Préparer un nouveau certificat*, chargez-le dans Entra à côté de l'ancien, puis *Tester et remplacer*. L'archivage n'est pas interrompu et le mode ne change pas.

## Option A — script (certificat fabriqué sur votre poste)

Prérequis : PowerShell 7.4+, `Install-Module Microsoft.Graph -Scope CurrentUser`.

```powershell
# 1. Créer l'application + le certificat (connexion interactive ; il faut Application Administrator,
#    et Privileged Role Administrator / Global Administrator pour accorder le consentement)
./scripts/New-ShareCellarApp.ps1 -Create -AppName "ShareCellar (test)"
#    -> ./sharecellar-entra-out/{cert.pem,key.pem,config.snippet.yaml}   (ignorés par git)

# 2. Lui donner l'accès LECTURE à UN site de test
./scripts/New-ShareCellarApp.ps1 -GrantSite -ClientId <client-id> `
  -SiteUrl https://<tenant>.sharepoint.com/sites/<site-de-test>

# 3. Vérifier qui a accès
./scripts/New-ShareCellarApp.ps1 -ListSite -SiteUrl https://<tenant>.sharepoint.com/sites/<site-de-test>
```

Ajoutez `-WhatIf` à n'importe quelle commande pour la simuler. Plus tard, pour le mode live sur ce site : `-GrantSite -Role write` (révoquez d'abord avec `-RevokeSite` ; le script ne sait pas modifier un rôle en place).

## Option B — portail (pas à pas)

1. **Centre d'administration Entra → Identité → Applications → Inscriptions d'applications → Nouvelle inscription.** Nom `ShareCellar`, *Comptes de cet annuaire d'organisation uniquement*. Pas d'URI de redirection. Inscrire. Notez l'**ID d'application (client)** et l'**ID de l'annuaire (locataire)**.
2. **Certificats et secrets → Certificats → Charger un certificat.** Créez d'abord une paire de clés :
   ```bash
   openssl req -x509 -newkey rsa:3072 -nodes -keyout key.pem -out cert.pem -days 730 -subj "/CN=ShareCellar"
   ```
   Chargez `cert.pem`. Gardez `key.pem` privé (il va dans le dossier `/config` du NAS, mode 600).
3. **Autorisations de l'API → Ajouter une autorisation → Microsoft Graph → Autorisations de l'application → `Sites.Selected`.** Puis **Accorder le consentement administrateur**.
4. Accordez à l'application un rôle **sur le site** (le portail ne sait pas le faire ; passez par Graph — toute identité autorisée à gérer les permissions du site) :
   ```http
   POST https://graph.microsoft.com/v1.0/sites/{site-id}/permissions
   {"roles": ["read"],
    "grantedToIdentities": [{"application": {"id": "<client-id>", "displayName": "ShareCellar"}}]}
   ```
   `{site-id}` se récupère avec `GET /v1.0/sites/<tenant>.sharepoint.com:/sites/<nom>`.

## Ensuite

Avec l'option A ou B, renseignez `tenant_id`, `client_id` et les chemins du certificat dans `config.yaml`, puis lancez `sharecellar auth-check`. Il affiche le tenant, l'application, les rôles applicatifs du jeton et, pour chaque site configuré, s'il est joignable et quelles bibliothèques existent.

Pour **ajouter un autre site plus tard** depuis l'interface (*Paramètres → Ajouter un site SharePoint*), accordez d'abord le rôle à l'application sur ce site (étape 4) : sans cela, la recherche du site renvoie « ShareCellar ne peut pas lire ce site ».

## Renouveler le certificat

La *Vue d'ensemble* prévient 60 jours avant l'expiration, puis signale en rouge un certificat expiré ou illisible ; si les [alertes](user-guide.md#les-alertes) sont activées, un message part aussi. Avec un secret client, ShareCellar ne connaît pas la date d'expiration : notez-la.

1. Créez une nouvelle paire de clés (commande `openssl` de l'option B).
2. **Certificats et secrets → Certificats → Charger un certificat** : ajoutez le nouveau `cert.pem` à l'application. L'ancien reste valable pendant ce temps.
3. Remplacez `cert.pem` et `key.pem` dans le dossier `config` du NAS, puis redémarrez le conteneur.
4. Lancez `sharecellar auth-check`, vérifiez que l'avertissement a disparu, puis retirez l'ancien certificat de l'application.

## Notes de sécurité

- `Sites.Selected` = moindre privilège. `auth-check` avertit si des rôles larges `Sites.*.All` sont présents.
- Le certificat expire (2 ans par défaut) : notez la date. Pour le renouveler, chargez un nouveau certificat puis remplacez les fichiers PEM.
- Ne mettez jamais la clé privée, un secret ou un identifiant de tenant dans git. Le dépôt fournit un détecteur de secrets (`scripts/check_secrets.py`) et un hook pre-commit.
- Révocable à tout moment : `-RevokeSite`, ou supprimez l'inscription de l'application.
