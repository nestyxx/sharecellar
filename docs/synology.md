# Déployer sur un NAS Synology (Container Manager)

Plateforme visée : DSM 7.2, Container Manager, x86_64 (ex. DS925+) ; les modèles arm64 utilisent l'image multi-architecture. (La première validation sur NAS fait partie du protocole de test : [testing.md](testing.md).)

## 1. Dossiers

À créer (File Station) :

```
/volume1/docker/sharecellar/config     config.yaml, et cert.pem, key.pem si la connexion y est déclarée   (lecture seule pour le conteneur)
/volume1/docker/sharecellar/data       state.db, clé de session, reports/, settings.yaml, identity/ (écrit par l'interface web)
/volume1/archives                      la cave — dossier partagé exposé en SMB sous \\NAS\archives ;
                                       un dossier par site, plus logs/ (journaux lisibles) et .sharecellar/ (caché)
```

Donnez à l'**utilisateur de service** qui fera tourner le conteneur les droits lecture/écriture sur `data` et `archives`, et lecture sur `config`. Ses identifiants s'obtiennent en SSH : `id <utilisateur>` → à reporter en `user: "uid:gid"` dans le fichier compose.

**Sauvegardez `data/` et l'archive (les journaux et métadonnées sont dans l'archive)** (Hyper Backup, snapshots). L'archive devient la seule copie des fichiers une fois supprimés de SharePoint.

## 2. Configuration

Copiez `config.example.yaml` vers `config/config.yaml` ; renseignez `destination.unc_prefix` (le chemin SMB que voient les utilisateurs, ex. `\\NAS\Archives`). Laissez `sites: []` et `mode: dry-run` : les sites et le mode se règlent ensuite dans l'interface.

La **connexion à Microsoft 365** se fait au choix dans l'interface (laissez `tenant_id`, `client_id` et `auth` en commentaire : un assistant s'ouvre après la création du compte) ou dans `config.yaml` avec `cert.pem` et `key.pem` (`chmod 600 config/key.pem`). Voir [entra-setup.md](entra-setup.md).

Une fois le conteneur lancé, **les sites, la rétention, la planification, le mode et le chemin des raccourcis se gèrent depuis l'interface web** (*Paramètres*) ; voir [layout-and-logs.md](layout-and-logs.md). Les chemins restent dans `config.yaml`.

## 3. Projet compose

Container Manager → **Projet → Créer** → collez `docker-compose.example.yml`, adaptez les trois chemins hôte et `user:`. Pour interdire tout passage en réel pendant une phase de test, ajoutez `SHARECELLAR_FORCE_DRY_RUN: "1"` (il l'emporte sur tout, interface comprise).

L'image vient de `ghcr.io/nestyxx/sharecellar` (voir [updates.md](updates.md) pour les mises à jour automatiques et la version figée). Pas d'accès au registre ? Construisez en local en SSH : `docker build -t sharecellar:local .`

## 4. Premières commandes

```bash
docker exec -it sharecellar sharecellar auth-check
docker exec -it sharecellar sharecellar audit            # rapport en lecture seule → data/reports/
docker exec -it sharecellar sharecellar user add admin   # compte de l'interface web (pas de mot de passe par défaut)
docker logs sharecellar | grep "première configuration"   # autre voie : jeton de première configuration dans l'interface
```

Ouvrez `http://<ip-du-nas>:8080` depuis le réseau local. L'interface refuse les adresses sources non privées. Les journaux sont en texte brut dans `\\NAS\archives\logs\` (ouvrez `journal.log`). **Ne publiez jamais le port sur Internet, ni via le reverse proxy Synology, sans HTTPS et authentification supplémentaire** — et mettez `web.secure_cookies: true` derrière HTTPS.

## 5. Accès SMB pour les raccourcis

Les utilisateurs ont besoin du droit de lecture sur `\\NAS\archives` (permissions DSM utilisateur/groupe) ; pour pouvoir **modifier** un fichier archivé, le droit d'écriture (voir [nas-edits.md](nas-edits.md)). Les raccourcis ouvrent `file://NAS/archives/…`. Préférez le **nom d'hôte** du NAS (DNS/réservation DHCP) à une adresse IP, et testez depuis un poste joint au domaine et un poste hors domaine.

### Masquer le dossier interne

Après le premier passage, `.sharecellar` apparaît dans l'Explorateur : sur un partage Synology, le point devant le nom ne suffit pas à le masquer. Depuis un poste Windows qui a le droit d'écriture sur le partage, une seule fois :

```powershell
attrib +h \\NAS\archives\.sharecellar
```

## 6. Aller plus loin

Suivez [testing.md](testing.md) : `dry-run` → `copy` → `live`. Pour passer en réel : donnez le droit Entra `write` sur le site concerné (de test d'abord), retirez `SHARECELLAR_FORCE_DRY_RUN` s'il est présent, choisissez **Réel** dans *Paramètres → Mode et sécurité*, puis relisez et autorisez le plan dans *Plan & autorisation*.

## Retour arrière

| Étape | Comment annuler |
|---|---|
| Mode `copy` | Supprimer les fichiers du dossier d'archive. SharePoint n'a jamais été touché. |
| Supprimé avec `deletion_method: recycle_bin` | Restaurer depuis la corbeille SharePoint (≈ 93 jours). |
| Supprimé avec `permanent` | `sharecellar restore <réf>` depuis la copie du NAS (hash vérifié). |
| Tout le déploiement | `sharecellar stop`, `revoke-deletions`, révoquer le droit Entra. |
