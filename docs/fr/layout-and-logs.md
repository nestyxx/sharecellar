# Arborescence sur le NAS, journaux et paramètres multi-sites

*English version: [../layout-and-logs.md](../layout-and-logs.md)*

## À quoi ressemble le dossier d'archive

Le dossier monté en `/archive` (la « cave ») contient vos fichiers **exactement comme dans SharePoint**, à sa racine, à côté de
deux éléments réservés :

```
\\NAS\archives\
├── Clients\                     ← vos dossiers SharePoint, noms et structure inchangés
├── Finance\
├── logs\                        ← journaux lisibles (voir plus bas)
└── .sharecellar\                ← interne : téléchargements temporaires + métadonnées (caché)
```

Avec **un site et une bibliothèque** (le cas courant), les fichiers sont à la racine, comme ci-dessus. Dès que vous archivez plusieurs sites
ou bibliothèques, ShareCellar ajoute un niveau de dossier pour qu'ils ne se mélangent jamais :

| Configuration | Où vont les fichiers |
|---|---|
| 1 site, 1 bibliothèque | `<racine>/<chemin dans SharePoint>` |
| 1 site, 2 bibliothèques | `<racine>/<bibliothèque>/<chemin>` |
| 2 sites, 1 bibliothèque chacun | `<racine>/<nom du site>/<chemin>` |
| 2 sites, plusieurs bibliothèques | `<racine>/<nom du site>/<bibliothèque>/<chemin>` |

On peut forcer ce choix avec `folder` sur un site ou une bibliothèque (une chaîne vide `""` veut dire « la racine ») :

```yaml
sites:
  - url: https://contoso.sharepoint.com/sites/Finance
    folder: ""                 # fichiers de Finance directement à la racine
    libraries: [{name: Documents}]
  - url: https://contoso.sharepoint.com/sites/Direction
    folder: Direction          # …et ceux-ci dans \\NAS\archives\Direction\
    libraries: [{name: Documents}]
```

ShareCellar **refuse de démarrer** (et la page Paramètres refuse d'enregistrer) quand deux bibliothèques tomberaient dans le même dossier ou dans
des dossiers imbriqués, en indiquant lesquelles. Un nom de dossier ne peut pas contenir `..` ni `<>:"|?*`, ni commencer par `logs` ou
`.sharecellar`. Si une bibliothèque SharePoint contient elle-même un dossier `logs` à sa racine, il est stocké sous `logs (SharePoint)` pour ne
pas être confondu avec les journaux.

Changer un `folder` plus tard ne **déplace pas** les fichiers déjà archivés (ils gardent le chemin inscrit au catalogue) ; cela s'applique aux
nouvelles archives. Décidez avant le premier passage en `live`.

### Le dossier caché `.sharecellar`

Les métadonnées de chaque fichier (identifiants et URL SharePoint, auteurs, dates, hash, liste des versions, résumé des permissions, étiquette de
rétention) sont écrites dans `.sharecellar/metadata/<même chemin>.json` : vos dossiers ne contiennent **que vos fichiers**. Si vous préférez l'ancien
comportement (un `<nom>.scmeta.json` à côté de chaque fichier), mettez `destination.sidecars: beside`. Sauvegardez `.sharecellar` avec le reste : c'est
lui qui relie un fichier à son emplacement SharePoint lors d'une restauration.

## Le dossier `logs`

Tout ce que fait ShareCellar est écrit, en texte brut, dans `<archive>/logs/` :

| Fichier | Contenu |
|---|---|
| `journal.log` | **Celui à lire.** Chaque action, jour par jour, une ligne chacune : quand, quel passage, ce qui s'est passé, quel fichier, quelle taille |
| `runs.log` | Une ligne par passage : heure de début, mode, résultat, compteurs |
| `runs/2026-12-21_0200_run-007.log` | Le détail d'un seul passage (même format que `journal.log`, uniquement ce passage) |
| `journal.jsonl` | La version infalsifiable (chaîne SHA-256, `sharecellar audit-verify`). Lisible par une machine, ne jamais modifier |

Exemple de `journal.log` :

```
--- 2026-12-21 ---
2026-12-21 02:00:01  #7   == Passage #7 démarre (live, planifié) ==
2026-12-21 02:00:09  #7   Copié                    Finance/Budget 2018.xlsx · 1.2 MiB
2026-12-21 02:00:09  #7   Vérifié                  Finance/Budget 2018.xlsx · 1.2 MiB · size + quickXorHash match
2026-12-21 02:00:10  #7   Supprimé de SharePoint   Finance/Budget 2018.xlsx · 1.2 MiB
2026-12-21 02:00:10  #7   Raccourci créé           Finance/Budget 2018.xlsx
2026-12-21 02:03:44  #7   == Passage #7 terminé : ok — 59 candidats, 52 archivés, 7 ignorés, 0 erreurs ==
```

Ces fichiers ne sont jamais tournés ni purgés : c'est votre piste d'audit. Ils sont écrits dans la langue de l'interface web (`web.language`), avec l'heure
du fuseau du conteneur (réglez `TZ`). Avec plusieurs sites, chaque ligne porte un préfixe `[site]`. Les mêmes fichiers se lisent et se
téléchargent depuis l'interface web (*Journal → Fichiers de logs*).

Mise à jour depuis la 0.1 : au premier démarrage, l'ancien contenu de `_ShareCellar/journal/` (ou `data/audit`) est déplacé dans `logs/` en gardant la
chaîne de hash intacte, et l'ancien dossier est supprimé une fois vide.

## La page Paramètres et le multi-sites

*Paramètres* dans l'interface web permet à un administrateur de :

- **ajouter un site SharePoint** : coller son adresse, ShareCellar le recherche et liste ses bibliothèques ; cocher celles à archiver, choisir le
  dossier du NAS (automatique, racine ou sous-dossier), une rétention pour le site et, si besoin, par bibliothèque, ainsi que des exclusions. Un aperçu
  en direct affiche le chemin exact sur le NAS et refuse les collisions ;
- **mettre en pause** un site (ni synchronisé ni archivé), le **modifier**, ou le **retirer** de la configuration (refusé tant qu'il contient des
  fichiers archivés : mettez-le plutôt en pause, les restaurations en ont besoin) ;
- régler la **rétention par défaut**, la **planification** (préréglages ou expression cron), le comportement face aux **modifications sur le NAS** et le
  **chemin réseau** utilisé dans les raccourcis.

Les changements s'appliquent immédiatement, sans redémarrer le conteneur (l'ordonnanceur recalcule le prochain passage).

### Où sont stockés les réglages

`config.yaml` est monté en lecture seule (il contient aussi les chemins du certificat) : l'interface web ne le réécrit donc jamais. Ses changements vont dans
**`/data/settings.yaml`**, superposé à `config.yaml` pour ces seules clés : `sites`, `defaults.retention`, `defaults.schedule`, `nas_edits`,
`destination.unc_prefix`. À la première sauvegarde, la configuration en cours est recopiée dans la surcouche. Une copie `.bak` de la précédente est conservée.

Tout ce qui touche à la sécurité reste dans `config.yaml`, volontairement hors de portée de l'interface web : `defaults.mode`, `safety.*`
(suppressions autorisées, méthode, limites), `auth`, `destination.root`, `web`. L'onglet *Sécurité et stockage* les affiche en lecture seule.

> Pour revenir à « `config.yaml` seul » : arrêtez le conteneur et supprimez `/data/settings.yaml`.
