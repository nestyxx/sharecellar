# Guide de déploiement — ShareCellar sur le NAS d'un client

*Pour les techniciens. English version: [Deployment guide](Deployment-Guide). Détails de référence dans le dépôt : `docs/entra-setup.md`, `docs/synology.md`, `docs/testing.md`.*

> Principe directeur : **rien ne se supprime dans SharePoint tant que les phases lecture seule ne sont pas validées**, et jamais sur un site que le client n'a pas explicitement désigné.

## 0. Avant de commencer — checklist client

- [ ] Quota SharePoint / nombre de fichiers : le dépassement est-il réel ? (Centre d'administration SharePoint → Sites actifs.)
- [ ] **Politiques de rétention, étiquettes Purview, conservations légales** : y en a-t-il ? Si oui, **exclure** les sites concernés (les conservations légales sont invisibles pour l'API).
- [ ] NAS : Synology DSM 7.2+, Container Manager, espace disque, **sauvegarde** (Hyper Backup / snapshots) : l'archive devient la seule copie.
- [ ] Qui accède aux fichiers archivés ? Groupes/droits SMB à prévoir (ils remplacent les droits SharePoint).
- [ ] Postes : Windows en réseau local ou VPN pour ouvrir les raccourcis. Les autres usages (Mac, mobile, web) ne fonctionneront pas pour les fichiers archivés.
- [ ] Accord écrit du client : sites visés, durée de rétention, dossiers à ne jamais archiver.

## 1. Créer l'application Entra (≈ 15 min)

Compte requis : Administrateur d'application cloud + Administrateur de rôle privilégié (ou Administrateur général) pour le consentement.

```powershell
./scripts/New-ShareCellarApp.ps1 -Create -AppName "ShareCellar - <client>"
./scripts/New-ShareCellarApp.ps1 -GrantSite -ClientId <client-id> -SiteUrl https://<tenant>.sharepoint.com/sites/<site-de-test>   # lecture seule
```

Le script produit `cert.pem`, `key.pem` et un extrait de configuration (dossier `sharecellar-entra-out/`, ignoré par git). **Ne jamais** envoyer la clé privée par e-mail ; la déposer directement dans `config/` sur le NAS (`chmod 600`). Notez la date d'expiration du certificat (2 ans) dans l'agenda de maintenance.

Procédure manuelle équivalente : `docs/entra-setup.md`.

## 2. Préparer le NAS

Dossiers : `docker/sharecellar/{config,data}` et un dossier partagé d'archives (ex. `\\NAS\Archives`). Utilisateur de service avec lecture/écriture sur `data` et `Archives`. Noter son `uid:gid` (`id <utilisateur>` en SSH). Détails : `docs/synology.md`.

## 3. Déployer

1. Copier `config.example.yaml` en `config/config.yaml` : `tenant_id`, `client_id`, chemins du certificat, `destination.unc_prefix`, site et bibliothèques, `retention`, exclusions. **Mode `dry-run`.**
2. Container Manager → Projet → coller `docker-compose.example.yml`, adapter chemins et `user:`. Garder `SHARECELLAR_FORCE_DRY_RUN: "1"`.
3. Vérifier :
   ```bash
   docker exec -it sharecellar sharecellar auth-check
   docker exec -it sharecellar sharecellar user add admin
   ```

## 4. Chiffrer le gain pour le client (lecture seule)

```bash
docker exec -it sharecellar sharecellar audit --probe-labels 200
```
Rapport HTML + CSV dans `data/reports/` : volume par tranche d'âge (> 1, 2, 3, 5 ans), par bibliothèque, top dossiers, gros fichiers, fichiers à problème, économie estimée.

## 5. Valider par phases (voir `docs/testing.md`)

| Phase | Action | Critère |
|---|---|---|
| 0 | Test des raccourcis `.url` sur le site de test | Double-clic OK sur un poste du LAN ; résultat documenté |
| 1 | `auth-check`, `audit` | Droits = `Sites.Selected` ; chiffres cohérents |
| 2 | `plan`, `run` (dry-run) | Liste conforme ; exclusions et épinglages respectés |
| 3 | `run --mode copy` | **Hash local = hash SharePoint** ; reprise après `docker kill` |
| 4 | `live` **sur le site de test uniquement** | Fichier supprimé, raccourci OK, `restore` identique, quota en baisse |

**Épingler avant le passage en live** (interface web → Explorateur) : dossiers de travail courants, modèles, dossiers soumis à obligation légale.

## 6. Passage en production (par site, avec accord du client)

1. Octroyer le rôle **`write`** sur ce site uniquement (`-RevokeSite` puis `-GrantSite -Role write`).
2. `config.yaml` : `mode: live`, `safety.allow_deletions: true`, `max_deletions_per_run` modeste (ex. 50) au début, `deletion_method: recycle_bin` pendant le premier mois. Retirer `SHARECELLAR_FORCE_DRY_RUN`.
3. `sharecellar plan` → relire la liste **avec le client** → `sharecellar confirm-deletions <id>` (ou dans l'interface, avec mot de passe).
4. Surveiller le premier passage de nuit (journal, `sharecellar status`), vérifier un raccourci depuis un poste client.
5. Augmenter les plafonds progressivement.

## 7. Exploitation

- **Surveillance** : `sharecellar status` (état, derniers passages, erreurs), onglet Journal, `audit-verify` (intégrité).
- **Arrêt d'urgence** : `sharecellar stop` / bouton de l'interface ; `resume` pour reprendre.
- **Mises à jour** : tirer la nouvelle image (tag de version), redémarrer le projet ; l'état SQLite est conservé.
- **Sauvegardes** : `data/` et le dossier d'archives, à chaque passage de nuit.
- **Certificat** : renouveler avant expiration (nouveau certificat dans l'app Entra, remplacer les PEM, redémarrer).
- **Fin de contrat** : `-RevokeSite`, supprimer l'app Entra, remettre les fichiers archivés si demandé (`restore`) ; le journal reste au client.

## 8. Dépannage rapide

| Symptôme | Piste |
|---|---|
| `auth-check` : échec d'authentification | Consentement administrateur manquant ; certificat expiré ou mauvais `client_id` |
| Site accessible mais bibliothèque introuvable | Nom exact de la bibliothèque (voir la liste affichée) |
| Tout est `skipped:retention_label_unreadable` | L'étiquette n'est pas lisible avec ces droits : voir `safety.on_label_unreadable`, vérifier la prise en charge de `Sites.Selected` |
| Erreurs 429/503 | Normal en cas de limitation ; le service réessaie avec `Retry-After`. Réduire la fréquence si persistant |
| Le raccourci ne s'ouvre pas | Poste hors LAN/VPN, nom d'hôte du NAS non résolu, droits SMB manquants |
| Le quota ne baisse pas | Politique de rétention conservant les contenus supprimés ; `deletion_method` = `recycle_bin` (vidage différé) |
