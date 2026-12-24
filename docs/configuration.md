# Référence de configuration

Fichier : `/config/config.yaml` (modifiable avec `-c` ou `SHARECELLAR_CONFIG`). Validé au démarrage avec des messages explicites, par exemple
`defaults.retention: invalid duration 'three years' (expected e.g. 90d, 18m, 3y)`. Voir [`config.example.yaml`](../config.example.yaml).

| Clé | Défaut | Rôle |
|---|---|---|
| `tenant_id`, `client_id` | — | Identifiants du tenant et de l'application Entra. Avec `auth` : les trois, ou aucun (la connexion se règle alors dans l'interface web, voir [entra-setup.md](entra-setup.md)) |
| `auth.type` | `certificate` | `certificate` (`cert_path` + `key_path`, PEM) ou `secret` (`client_secret_file` ou `client_secret_env` ; jamais en clair) |
| `data_dir` | `/data` | État SQLite, rapports, clé de session, `settings.yaml` |
| `journal_dir` | `<destination.root>/logs` | Journaux lisibles (`journal.log`, `runs.log`, `runs/`) et `journal.jsonl` chaîné. Conservés avec l'archive, jamais tournés. Voir [layout-and-logs.md](layout-and-logs.md) |
| `destination.root` | `/archive` | Dossier du NAS monté (la cave). Il contient un dossier par site ; `logs/` et `.sharecellar/` sont réservés |
| `destination.sidecars` | `hidden` | `hidden` : métadonnées dans `.sharecellar/metadata/…json` · `beside` : `<nom>.scmeta.json` à côté de chaque fichier |
| `destination.unc_prefix` | `""` | Chemin inscrit dans les raccourcis, ex. `\\NAS\Archives`. Pas de lettre de lecteur. |
| `destination.max_path_length` | 240 | Plus long chemin relatif à l'archive ; les composants trop longs sont raccourcis avec un hash stable. 240 garde les chemins UNC utilisables dans l'Explorateur. |
| `defaults.retention` | `3y` | `Nd`, `Nm`, `Ny` — mesuré sur `lastModifiedDateTime` (jamais la date d'accès) |
| `defaults.mode` | `dry-run` | `dry-run` · `copy` · `live` |
| `defaults.max_deletions_per_run` | 200 | Plafond dur de suppressions par passage |
| `defaults.schedule` | `0 2 * * *` | Cron (fuseau du conteneur) |
| `defaults.min_size_bytes` / `max_file_size_gb` | 0 / 250 | Filtres de taille |
| `nas_edits.mode` | `manual` | Que faire quand un fichier archivé est modifié sur le NAS : `manual` (le signaler, remonter à la demande) ou `auto` (remonter une fois laissé tranquille). Voir [nas-edits.md](nas-edits.md) |
| `nas_edits.settle_minutes` / `scan_minutes` | 30 / 15 | `auto` : temps de calme avant la remontée / fréquence d'analyse du NAS |
| `safety.allow_deletions` | `false` | Seconde clé de `live` |
| `safety.deletion_method` | `recycle_bin` | `recycle_bin` (DELETE simple, récupérable) ou `permanent` (libère le quota aussitôt) |
| `safety.on_label_unreadable` | `skip` | Quand une étiquette Purview est illisible : ignorer le fichier (sûr) ou passer outre |
| `safety.kill_switch_file` | `/data/STOP` | Si ce fichier existe, les passages s'arrêtent à l'étape suivante |
| `safety.error_rate_threshold` / `_min_samples` | 0.2 / 10 | Interrompt un passage quand erreurs/traités dépasse le seuil |
| `limits.*` | 16 Mo, 6, 120 s | Taille d'un morceau de téléchargement, nouvelles tentatives sur 429/5xx, délai d'une requête |
| `stub.enabled` | `true` | `false` : aucun raccourci n'est laissé dans SharePoint ; les fichiers se retrouvent sur le NAS ou dans le catalogue (réglable aussi dans l'interface) |
| `stub.type` / `stub.suffix` | `url` / ` (archivé).url` | Format du raccourci et suffixe du nom (`txt` écrit un pointeur en texte brut) |
| `web.*` | port 8080, `fr` | Interface. `allowed_networks` : plages privées uniquement par défaut. |
| `sites[].url` | — | `https://<tenant>.sharepoint.com/sites/<nom>` |
| `sites[].label` | nom du site | Nom affiché (sert aussi au dossier NAS automatique quand il y a plusieurs sites) |
| `sites[].enabled` | `true` | `false` met le site en pause : ni synchronisé ni archivé |
| `sites[].folder` | fin de l'adresse du site | Nom du dossier du site sur le NAS (`/sites/Compta` → `Compta`). Chaque site a toujours son propre dossier ; à choisir avant le premier archivage |
| `sites[].retention` | — | Défaut du site |
| `sites[].shortcuts` | `stub.enabled` | Raccourci pour ce site : `true` ou `false` |
| `sites[].libraries[]` | obligatoire | **Liste explicite** ; rien n'est touché hors de cette liste. `name`, `retention` optionnelle, globs `exclude`, `only` (n'archiver que ces dossiers), `opt_in` (`true` : rien tant que rien n'est choisi), `folder` (sous-dossier du site ; par défaut aucun pour « Documents », le nom de la bibliothèque pour les autres) |

**Choisir ce qui est archivé** : dans l'interface, à l'aide des cases de l'*Explorateur*. Le choix le plus proche l'emporte (un fichier sur son dossier, un dossier sur la bibliothèque). Sans interface, `only` limite la bibliothèque à des dossiers ; un choix fait dans l'Explorateur l'emporte. Une bibliothèque déclarée dans `config.yaml` sans `only` ni `opt_in` est prise en entier. Rien de ce qui est écarté n'est copié ni supprimé, y compris par « Archiver maintenant » et pour les copies faites auparavant.

Priorité de la rétention : **règle de dossier (interface) > bibliothèque > site > défaut**.

Globs : `*` dans un dossier, `**` à travers les dossiers, un motif sans `/` correspond au nom de fichier n'importe où, sans tenir compte de la casse. Les chemins sont relatifs à la racine de la bibliothèque.

## Variables d'environnement

| Variable | Effet |
|---|---|
| `SHARECELLAR_CONFIG` | Chemin de la configuration |
| `SHARECELLAR_FORCE_DRY_RUN=1` | Force `dry-run` quoi que disent la configuration et l'interface web |
| `SHARECELLAR_NEW_PASSWORD` | `sharecellar user add` non interactif |
| `SHARECELLAR_DEBUG=1` | Expose le schéma OpenAPI sur `/api/openapi.json` |

## Réglages modifiés dans l'interface web

La page *Paramètres* écrit `sites`, `defaults.retention`, `defaults.schedule`, `defaults.mode`, `defaults.max_deletions_per_run`, `safety.allow_deletions`, `safety.deletion_method`, `nas_edits`, `stub.enabled` et `destination.unc_prefix` dans `/data/settings.yaml`, qui
l'emporte sur `config.yaml` pour ces seules clés. Les chemins, l'accès web et les autres garde-fous restent dans `config.yaml`. La connexion à Microsoft 365 n'est pas dans `settings.yaml` : sans `tenant_id`, `client_id` ni `auth` dans `config.yaml`, l'assistant la range dans `/data/identity/`. Voir
[layout-and-logs.md](layout-and-logs.md#la-page-paramètres-et-le-multi-sites).

Les réglages de l'onglet *Alertes* sont à part, dans `/data/notifications.json` (ils contiennent le mot de passe SMTP et le jeton ntfy). Voir
[Les alertes](user-guide.md#les-alertes).

## Règles créées dans l'interface

Stockées en base (choix « archiver ou non » et rétentions par dossier), héritées par les sous-éléments, exportables en YAML avec le bouton *Règles → Exporter*.
