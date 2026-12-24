# Arborescence sur le NAS, journaux et paramètres multi-sites

## À quoi ressemble le dossier d'archive

Le dossier monté en `/archive` (la « cave ») contient **un dossier par site SharePoint**, à côté de deux éléments réservés.
Dans le dossier d'un site, les fichiers sont rangés **exactement comme dans sa bibliothèque « Documents »** :

```
\\NAS\archives\
├── Compta\                      ← le site /sites/Compta
│   ├── Clients\                 ← vos dossiers SharePoint, noms et structure inchangés
│   ├── Finance\
│   └── Contrats\                ← une deuxième bibliothèque du même site
├── Direction\                   ← le site /sites/Direction
├── logs\                        ← journaux lisibles (voir plus bas)
└── .sharecellar\                ← interne : téléchargements temporaires + métadonnées (caché)
```

| Bibliothèque | Où vont les fichiers |
|---|---|
| La bibliothèque par défaut (« Documents ») | `<racine>/<site>/<chemin dans SharePoint>` |
| Toute autre bibliothèque | `<racine>/<site>/<bibliothèque>/<chemin>` |

Le chemin **ne dépend jamais du nombre de sites ou de bibliothèques configurés** : en ajouter un plus tard ne change rien pour les
autres, et aucun raccourci `.url` n'est cassé. Le nom du dossier d'un site est la fin de son adresse (`/sites/Compta` → `Compta`), pas son
nom affiché. On peut choisir un autre nom avec `folder`, **avant** le premier archivage :

```yaml
sites:
  - url: https://contoso.sharepoint.com/sites/Finance
    folder: Comptabilite       # \\NAS\archives\Comptabilite\ au lieu de ...\Finance\
    libraries: [{name: Documents}]
```

ShareCellar **refuse de démarrer** (et la page Paramètres refuse d'enregistrer) quand deux bibliothèques tomberaient dans le même dossier ou dans
des dossiers imbriqués, en indiquant lesquelles. Un nom de dossier ne peut pas contenir `..` ni `<>:"|?*`, ni commencer par `logs` ou
`.sharecellar`. Si la bibliothèque « Documents » contient un dossier qui porte le nom d'une autre bibliothèque du site, il est stocké avec le
suffixe `(SharePoint)` pour que les deux ne se mélangent pas.

Une fois des fichiers archivés, **leur dossier est figé** : la page Paramètres refuse de le changer ou de retirer la bibliothèque. Une
modification à la main dans `config.yaml` ne déplace rien : les fichiers déjà archivés gardent le chemin inscrit au catalogue.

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

Ces fichiers ne sont jamais tournés ni purgés : c'est votre piste d'audit. Ils sont écrits en français, avec l'heure
du fuseau du conteneur (réglez `TZ`). Avec plusieurs sites, chaque ligne porte un préfixe `[site]`. Les mêmes fichiers se lisent et se
téléchargent depuis l'interface web (*Journal → Fichiers de logs*).

Mise à jour depuis la 0.1 : au premier démarrage, l'ancien contenu de `_ShareCellar/journal/` (ou `data/audit`) est déplacé dans `logs/` en gardant la
chaîne de hash intacte, et l'ancien dossier est supprimé une fois vide.

## La page Paramètres et le multi-sites

*Paramètres* dans l'interface web permet à un administrateur de :

- **ajouter un site SharePoint** : coller son adresse, ShareCellar le recherche et liste ses bibliothèques ; cocher celles à archiver, choisir le
  nom du dossier du NAS (au nom du site, ou un autre), une rétention pour le site et, si besoin, par bibliothèque, ainsi que des exclusions. Un aperçu
  en direct affiche le chemin exact sur le NAS et refuse les collisions ;
- **mettre en pause** un site (ni synchronisé ni archivé), le **modifier**, ou le **retirer** de la configuration (refusé tant qu'il contient des
  fichiers archivés : mettez-le plutôt en pause, les restaurations en ont besoin) ;
- régler la **rétention par défaut**, la **planification** (préréglages ou expression cron), le comportement face aux **modifications sur le NAS** et le
  **chemin réseau** utilisé dans les raccourcis.

Les changements s'appliquent immédiatement, sans redémarrer le conteneur (l'ordonnanceur recalcule le prochain passage).

### Où sont stockés les réglages

`config.yaml` est monté en lecture seule (il contient aussi les chemins du certificat) : l'interface web ne le réécrit donc jamais. Ses changements vont dans
**`/data/settings.yaml`**, superposé à `config.yaml` pour ces seules clés : `sites`, `defaults.retention`, `defaults.schedule`, `defaults.mode`,
`defaults.max_deletions_per_run`, `safety.allow_deletions`, `safety.deletion_method`, `nas_edits`, `stub.enabled`, `destination.unc_prefix`.
Une copie `.bak` de la précédente est conservée. Le mode n'y est écrit que s'il a été changé dans l'interface.

Restent dans `config.yaml`, hors de portée de l'interface web : `auth`, `destination.root`, `web` et les autres garde-fous (`safety.kill_switch_file`,
taux d'erreurs, étiquettes). `SHARECELLAR_FORCE_DRY_RUN` et le fichier d'arrêt d'urgence l'emportent sur tout.

> Pour revenir à « `config.yaml` seul » : arrêtez le conteneur et supprimez `/data/settings.yaml`.
