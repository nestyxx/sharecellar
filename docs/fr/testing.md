# Protocole de test (lecture seule d'abord)

*English version: [../testing.md](../testing.md)*

**Règle : rien n'est supprimé dans SharePoint pendant les phases 0 à 3.** Seul le site de test désigné pour ShareCellar est utilisé. Chaque étape destructive a un retour arrière documenté.

Les tests automatisés (`pytest`, sans tenant) couvrent le moteur contre un double Graph en mémoire : reprise après plantage à chaque étape, hash différent, ETag modifié entre la copie et la suppression, arrêt d'urgence, plafonds de suppression, exclusions, restauration, l'API web et ses garde-fous (dont les paramètres multi-sites et les journaux). Les phases ci-dessous valident ce qu'un double ne peut pas : les vrais services Microsoft.

## Quel site, quels droits

| Phase | Site | Rôle Entra | Écritures dans SharePoint |
|---|---|---|---|
| 1–2 (`auth-check`, `audit`, `plan`, dry-run) | le site réel convient | **`read`** | impossibles (Microsoft refuse) |
| 3 (`copy`) | site réel (à limiter avec `exclude`) ou site de test | **`read`** | impossibles |
| 0, `testdata`, 4 (`live`) | **site de test dédié uniquement** | `write` sur ce site seulement | oui, sur des fichiers jetables |

Avec `read`, un bug ou une mauvaise configuration ne peut pas modifier SharePoint : l'API rejette l'appel. Commencez par là.

**Antidater des fichiers.** La date de dernière modification ne s'édite pas dans l'interface SharePoint, mais Microsoft Graph l'accepte (`PATCH …/items/{id}` avec `fileSystemInfo.lastModifiedDateTime`) sur un site où l'application a `write`. `sharecellar testdata` le fait pour créer des fichiers qui paraissent avoir 6, 8 ou 9 ans, afin de tester réellement les règles d'âge. Il refuse de tourner sur un site absent du fichier de configuration et exige `--yes-write`.

## Phase 0 — raccourcis et bases de Graph (manuelle, ~30 min, site de test uniquement)

But : savoir si des raccourcis `.url` vers un chemin UNC fonctionnent dans une bibliothèque SharePoint de votre tenant, avant de s'y fier.

1. Dans la bibliothèque de test, envoyez (navigateur *et* client de synchronisation OneDrive) ces fichiers, en remplaçant le nom du NAS :

   | Fichier | Contenu |
   |---|---|
   | `t1.url` | `[InternetShortcut]` / `URL=file://NAS/Archives/test.txt` |
   | `t2.url` | `[InternetShortcut]` / `URL=file:////NAS/Archives/test.txt` |
   | `t3.url` | `[InternetShortcut]` / `URL=\\NAS\Archives\test.txt` |
   | `t4.lnk` | un raccourci Windows vers `\\NAS\Archives\test.txt` |
   | `t5.txt` | pointeur en texte brut (format de repli) |
2. Notez dans le tableau : envoi accepté ? synchronisé par OneDrive sur un PC Windows ? **le double-clic ouvre-t-il le fichier du NAS** (réseau local) ? une alerte de sécurité (Mark of the Web, mode protégé) ? comportement depuis l'interface web SharePoint, Teams, un Mac, un téléphone ?
3. Si `.url` ne fonctionne pas, passez `stub.type` à `txt` (ou ouvrez une issue avec vos constats) ; le moteur gère les deux.

| Test | Envoi | Synchro OneDrive | S'ouvre sur un PC du réseau | Alerte | Web / Teams / Mac / mobile |
|---|---|---|---|---|---|
| `.url` file:// | ? | ? | ? | ? | ? |
| `.url` file://// | ? | ? | ? | ? | ? |
| `.url` UNC | ? | ? | ? | ? | ? |
| `.lnk` | ? | ? | ? | ? | ? |

## Phase 1 — `auth-check` et `audit` (rôle lecture seule)

Accordez à l'application le rôle **read** sur le site de test (script, `-Role read`), mettez `mode: dry-run`, `SHARECELLAR_FORCE_DRY_RUN=1`.

```bash
sharecellar auth-check      # tenant, rôles de l'application, site + bibliothèques joignables, quota
sharecellar audit --probe-labels 200
```

Critères de réussite : jeton obtenu ; seulement `Sites.Selected` ; site et bibliothèque de test trouvés ; les compteurs du rapport d'audit correspondent à ce que vous voyez dans SharePoint ; le test des étiquettes dit si `retentionLabel` est lisible.

## Phase 2 — `plan` et dry-run

```bash
sharecellar plan --all       # liste les candidats ; rien n'est copié
sharecellar run              # dry-run : n'écrit que des lignes « détecté » au journal
```

Critères : le plan correspond aux attentes (exclusions, épinglages, fichiers extraits) ; `status` et l'interface web concordent ; le journal se vérifie (`audit-verify`).

## Phase 3 — mode `copy` (pilote, toujours en lecture seule sur SharePoint)

Générez des données représentatives sur le **site de test** (il faut un rôle d'écriture sur le *site de test uniquement* ; le générateur refuse les autres sites) :

```bash
sharecellar testdata --site https://<tenant>.sharepoint.com/sites/<site-de-test> --library Documents --big-mb 300 --yes-write
```

Il envoie des fichiers de tailles variées avec des dates de modification **antidatées**, des noms piégeux (accents en NFD, `#`, `%`, `&`, noms très longs, arborescence profonde, fichier vide), un fichier extrait et un gros fichier. Puis :

```bash
sharecellar run --mode copy
```

Critères de réussite — les trois premiers sont les inconnues clés :

- [ ] notre quickXorHash calculé localement **égale** celui que rapporte SharePoint, sur chaque fichier (sinon `hash_mismatch` apparaît au journal et rien n'est supprimé) ;
- [ ] le fichier extrait est ignoré (`skipped:checked_out`) ;
- [ ] un fichier portant une étiquette Purview (si vous pouvez en créer une) est ignoré ;
- [ ] les fichiers arrivent à la racine du dossier d'archive (même arborescence que SharePoint) avec les bonnes dates de modification, et un fichier de métadonnées sous `.sharecellar/metadata/` ;
- [ ] le fichier de 300 Mo se télécharge par plages ; tuez le conteneur en plein téléchargement (`docker kill`) et relancez : il reprend et vérifie.

**Retour arrière :** supprimer le dossier d'archive. SharePoint n'a pas été modifié.

## Phase 4 — `live`, site de test uniquement

1. Passez le droit Entra de **ce site seulement** en `write`.
2. `mode: live`, `safety.allow_deletions: true`, `deletion_method: recycle_bin`, `max_deletions_per_run: 5`, retirez `SHARECELLAR_FORCE_DRY_RUN`.
3. `sharecellar plan` → **relisez la liste exacte** → `sharecellar confirm-deletions <plan-id>` (ou dans l'interface).
4. `sharecellar run`.

Critères : fichier vérifié, supprimé, **raccourci créé et fonctionnel**, journal complet ; `sharecellar restore <réf>` remet un fichier identique (hash) et supprime le raccourci ; interrompre un passage ne perd rien ; puis `deletion_method: permanent` et vérifiez que le **quota du site baisse vraiment** (et notez si une politique de rétention l'en empêche).

**Retour arrière :** les suppressions via la corbeille se restaurent depuis SharePoint pendant ~93 jours ; sinon `sharecellar restore` depuis le NAS.

## Phase 5 — travail sur le NAS et multi-sites

1. Modifiez un fichier archivé sur le NAS : il doit apparaître « Modifié sur le NAS » dans les minutes qui suivent (*Catalogue → Modifiés sur le NAS*), puis remonter (manuel : bouton ; auto : après `settle_minutes`).
2. Dans *Paramètres*, ajoutez un second site (en lecture seule), vérifiez l'aperçu du chemin NAS, enregistrez, et contrôlez que le prochain passage l'inventorie.
3. Ouvrez `logs/journal.log` sur le partage depuis un poste : les lignes doivent être lisibles sans outil.

## Tests d'intégration (optionnels, il faut un tenant)

```bash
SHARECELLAR_IT_CONFIG=/chemin/test-config.yaml pytest -m integration          # contrôles en lecture seule
SHARECELLAR_IT_ALLOW_WRITE=1 SHARECELLAR_IT_CONFIG=... pytest -m integration   # génère aussi des données + mode copy
```

Ils sont ignorés tant que la variable n'est pas définie et ne touchent jamais un site absent de ce fichier de configuration.
