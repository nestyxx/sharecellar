# Journal des versions

Toutes les modifications notables sont consignées ici. Format inspiré de Keep a Changelog ; les versions suivent SemVer.

## [0.10.0] - 2026-12-24

### Ajouté
- **Alertes par e-mail (SMTP) et par ntfy** (Paramètres → Alertes), chaque canal s'activant à part : un message à chaque échec (passage, inventaire, passage interrompu, envoi de fichiers en erreur) et avant l'expiration du certificat (60, 30, 14, 7 et 1 jours, puis à l'expiration). **Rapport quotidien** à activer, à l'heure choisie. Bouton de test ; un envoi qui échoue est signalé sur la *Vue d'ensemble*.
- La *Vue d'ensemble* signale le dernier échec : passage en échec ou arrêté avant la fin, passage qui n'a pas pu démarrer, inventaire en erreur. Il reste affiché tant qu'aucun passage n'a réussi depuis, puis une ligne discrète le rappelle pendant 30 jours.
- La *Vue d'ensemble* prévient quand le certificat Entra expire dans moins de 60 jours, et signale un certificat expiré ou illisible. Marche à suivre dans [docs/entra-setup.md](docs/entra-setup.md).
- **Assistant de premier démarrage** (Paramètres → Connexion) : sans `tenant_id`, `client_id` ni `auth` dans `config.yaml`, ShareCellar démarre « non connecté » et l'interface génère le certificat (clé privée dans `/data/identity/`, jamais transmise), donne la partie publique à charger dans Entra, puis teste et active la connexion. Tenant et application sont ensuite verrouillés ; le certificat se renouvelle depuis la même page, après un test réussi.
- **Tester la connexion** depuis l'interface (équivalent de `auth-check`), avec les erreurs Microsoft courantes expliquées en français.
- Commande `sharecellar identity show|reset`.
- `scripts/New-ShareCellarApp.ps1 -CertPath` : créer l'application avec le certificat de l'assistant.

### Modifié
- Paramètres → Mode et sécurité : « Suppressions maximum par passage » reste visible quel que soit le mode (grisé hors mode Réel), avec une explication plus claire.
- Message en français quand le maximum de suppressions par passage est atteint.
- `config.example.yaml` : la connexion à Microsoft 365 est en commentaire. Une configuration existante qui la déclare ne change pas de comportement.

### Corrigé
- Un passage coupé par un arrêt ou un redémarrage restait « en cours » pour toujours : il est désormais marqué en échec au démarrage suivant.
- Une erreur survenue hors d'un passage n'était gardée qu'en mémoire, et jamais affichée ; celle d'un passage ou d'un inventaire lancé depuis l'interface n'était même pas retenue.

## [0.9.0] - 2026-12-24

### Ajouté
- **Le mode se choisit dans l'application** (Paramètres → Mode et sécurité) : simulation, copie ou réel, suppression vers la corbeille ou définitive, maximum par passage. Le réel demande le mot de passe et une nouvelle relecture du plan. `SHARECELLAR_FORCE_DRY_RUN` reste un verrou que l'interface ne peut pas lever.
- L'Explorateur signale aussi les fichiers anciens **non cochés**, dossier par dossier.
- Un site ajouté ou une bibliothèque ajoutée est inventorié aussitôt.

### Modifié
- « Sous-dossier de la bibliothèque » devient « Sous-dossier sur le NAS », avec sa valeur automatique affichée et une explication ; l'aperçu du chemin suit la saisie.
- Une restauration demandée hors mode réel est refusée tout de suite, avec la marche à suivre.
- Les exemples de configuration et de compose partent sans site fictif et sans simulation forcée.
- Messages restés en anglais traduits (états du catalogue, motifs d'exclusion, jeton de première configuration, progression).

### Corrigé
- Champs décalés quand un libellé passait sur deux lignes.
- Un changement de la fréquence de contrôle du NAS était ignoré jusqu'au redémarrage.

## [0.8.0] - 2026-12-24

### Modifié
- **Ce qui est archivé se choisit dans l'Explorateur**, case à cocher sur chaque dossier, fichier ou bibliothèque entière. Le champ « Archiver seulement ces dossiers » des Paramètres disparaît (la clé `only` reste lue dans la configuration), de même que « Ne jamais archiver » : décocher fait la même chose.
- Un site **ajouté depuis l'interface** n'archive rien tant que rien n'y est coché (`opt_in`).
- Cocher quelque chose après avoir autorisé les suppressions redemande la relecture du plan, y compris quand on retire une ancienne exclusion.
- Un choix ou une rétention suivent le dossier quand il est renommé ou déplacé dans SharePoint.

### Corrigé
- L'Explorateur ne propose plus les bibliothèques retirées des réglages (elles provoquaient une erreur).

## [0.7.0] - 2026-12-23

### Ajouté
- **Archiver seulement certains dossiers** (Paramètres, ou `only` dans la configuration) : pour essayer sur un dossier avant d'ouvrir à toute la bibliothèque. La limite est revérifiée juste avant chaque suppression, et l'élargir redemande une autorisation.
- **Corbeilles SharePoint** : accès direct aux deux corbeilles de chaque site depuis la vue d'ensemble.

## [0.6.2] - 2026-12-23

### Corrigé
- Un fichier réécrit par SharePoint pendant son téléchargement, et devenu plus court, donnait l'erreur obscure « Graph 416 ». La copie partielle est maintenant écartée, l'erreur est expliquée et le fichier repris au passage suivant.

### Documentation
- Masquer le dossier interne `.sharecellar` pour les postes Windows (guide Synology).

## [0.6.1] - 2026-12-23

### Modifié
- **Logo** : trois cercles qui évoquent SharePoint, dans le carré arrondi (il remplace la voûte et sa boîte).

### Corrigé
- **Sécurité des suppressions** : après un pilote en mode copie, une copie effacée ou modifiée sur le NAS n'était pas revérifiée, et le passage en mode réel pouvait supprimer l'original de SharePoint sans copie valable. La copie est maintenant relue (empreinte comprise) juste avant toute suppression ; si elle manque ou a changé, elle est refaite d'abord, et une copie modifiée est gardée à côté.
- Un passage lancé en ligne de commande pouvait tourner en même temps que celui de l'interface ou de la nuit : un verrou commun l'empêche.

## [0.6.0] - 2026-12-23

### Modifié
- **Interface beaucoup plus rapide sur les gros sites.** Sur une bibliothèque de 180 000 éléments : vue « Archivables » de 98 s à 0,02 s, plan de 6 s à 0,04 s, racine de l'explorateur de 6 s à 1,3 s puis 0,06 s. Les gros calculs sont gardés en mémoire tant que rien ne change, et préparés en arrière-plan.
- **Listes par pages de 100** (archivables, plan, catalogue, journal) ; dans l'arborescence, un bouton « Afficher la suite » complète le dossier.
- Une barre en haut de l'écran signale qu'une réponse est en cours.
- **Nouveau logo** : une voûte de cave et sa boîte d'archives.
- Base de données : index ajoutés et compteur de modifications (créés tout seuls au démarrage).

### Corrigé
- L'arborescence s'arrêtait à 2 000 éléments par dossier sans le dire.
- Les tailles pouvaient passer à la ligne entre le nombre et l'unité.
- Une réponse arrivée tard pouvait remplacer la page ouverte entre-temps.

## [0.5.0] - 2026-12-22

### Ajouté
- **Raccourci facultatif** : on peut choisir de ne rien laisser dans SharePoint à la place d'un fichier archivé, pour tout le monde (Paramètres → Général, ou `stub.enabled: false`) ou site par site (`sites[].shortcuts`). Le fichier se retrouve alors sur le NAS ou dans le Catalogue, d'où on le restaure. Les raccourcis déjà posés restent.
- **Explorateur** : vue « Archivables » (liste à plat des fichiers qui peuvent partir, du plus ancien au plus récent) et liste « Anciens depuis plus de » (réglage en place, ou 1 à 5 ans pour voir ce que donnerait une autre durée ; aucune règle n'est modifiée).

### Modifié
- **Interface alignée sur WebGest** : même hauteur pour les boutons, champs et listes, listes déroulantes de même style, titres, tableaux, menu repliable et compte en bas de menu.
- **Le thème sombre est retiré.**
- Les durées de rétention se choisissent partout dans la même liste ; les tailles s'affichent en o, Ko, Mo, Go.

### Corrigé
- Le nombre de fichiers anciens d'un dossier ignorait ses règles de rétention, les dossiers épinglés et les exclusions.
- Affichage sur téléphone : arborescence, cartes des sites et tableaux débordaient.
- `sharecellar status` affichait « UTC » à côté d'une heure locale.

## [0.4.0] - 2026-12-22

### Modifié (changement d'arborescence)
- **Un dossier par site, toujours**, même avec un seul site. Les fichiers de la bibliothèque « Documents » sont directement dans ce dossier, les autres bibliothèques dans un sous-dossier à leur nom. Le chemin ne dépend plus du nombre de sites ou de bibliothèques : en ajouter un ne déplace rien. L'écriture à la racine (`folder: ""`) n'existe plus.
- Le dossier d'un site porte la fin de son adresse, et non plus son nom affiché.
- La page Paramètres refuse de changer le dossier d'une bibliothèque qui contient déjà des archives, ou de la retirer.
- La planification (cron) suit l'heure du conteneur (`TZ`) et non plus UTC.

### Corrigé
- **Autorisation de suppression bibliothèque par bibliothèque.** Auparavant, un site ajouté après la confirmation était supprimé sans relecture. Il est maintenant seulement copié tant qu'un plan n'est pas confirmé ; même chose après un raccourcissement de la rétention. **Après la mise à jour, il faut confirmer à nouveau un plan.**
- Un raccourci impossible à créer cinq fois de suite ne rend plus le fichier non restaurable.
- Un fichier restauré sous un autre nom, ou déplacé ensuite, n'est plus réarchivé au passage suivant.
- La longueur maximale des chemins tient compte du dossier du site.
- La date du dernier inventaire s'affichait en UTC.
- Des messages encore en anglais (ligne de commande, erreurs de configuration, journal, fiches de description) sont traduits.

## [0.3.1] - 2026-12-21

### Modifié
- Journaux : les modes s'affichent en français (simulation, copie, réel) et les détails d'action sont traduits.
- Captures d'écran de la documentation mises à jour.

## [0.3.0] - 2026-12-21

### Modifié
- **Tout en français** : interface web, journaux (`logs/`), documentation, README, SECURITY, CONTRIBUTING et ce journal des versions. Le sélecteur de langue et les versions anglaises sont supprimés ; la clé `web.language` est conservée mais ignorée.
- Logo et icône du navigateur identiques à ceux des autres applications Arobase (« a » blanc sur fond arrondi, aux couleurs de ShareCellar).
- Pied de page à la manière de WebGest : mentions, version de ShareCellar, crédits. La version n'est plus dans l'en-tête du menu.
- Explorateur : bouton « ⋯ » de largeur fixe, colonnes mieux espacées.
- Les textes du journal (détails d'action, motifs d'exclusion) sont aussi en français ; la CLI ne plante plus sur un nom de fichier non affichable dans une console Windows.
- Sur le site de test, `testdata` génère désormais de **vrais** fichiers Word, Excel, PDF, JPEG et texte (ouvrables) au lieu d'octets aléatoires (les fichiers Office ouvrables permettent de valider les raccourcis de bout en bout : ouverture dans Word et Excel depuis un raccourci `.url` confirmée).

## [0.2.0] - 2026-12-21

### Modifié (changement d'arborescence)
- **Arborescence à plat.** Les fichiers sont écrits à la **racine** du dossier d'archive, dans leur structure SharePoint d'origine. Un sous-dossier site/bibliothèque n'est ajouté que si plusieurs sites ou bibliothèques sont archivés (modifiable avec `folder` sur un site ou une bibliothèque). Les archives existantes gardent les chemins enregistrés dans le catalogue.
- **Journaux lisibles dans `<archive>/logs/`** : `journal.log` (lisible, jour par jour), `runs.log` (une ligne par passage), `runs/<date>_run-N.log`, et le `journal.jsonl` chaîné. L'ancien contenu de `_ShareCellar/journal/` (ou `data/audit`) est migré automatiquement au premier démarrage, chaîne intacte.
- Les métadonnées de chaque fichier passent dans un dossier caché `.sharecellar/metadata/` (téléchargements temporaires dans `.sharecellar/tmp/`) ; `destination.sidecars: beside` rétablit l'ancien `<nom>.scmeta.json` à côté de chaque fichier.
- Interface web refaite dans le langage visuel de WebGest (à plat, accent par module, thème sombre, version mobile).
- `/api/overview` et l'interface affichent une carte par site SharePoint avec son dossier NAS, sa rétention et le volume archivé.

### Ajouté
- **Page Paramètres** (web) : ajouter un site SharePoint (recherche par adresse, choix des bibliothèques, dossier NAS, rétention, exclusions, aperçu du chemin et contrôle des collisions), mettre en pause, modifier, retirer, rétention par défaut, planification (préréglages ou cron), comportement des modifications faites sur le NAS, chemin réseau des raccourcis. Appliqué sans redémarrage ; stocké dans `/data/settings.yaml` (superposé à `config.yaml` ; le mode et les garde-fous restent dans `config.yaml`).
- Options `sites[].label`, `sites[].enabled`, `sites[].folder`, `libraries[].folder`, `destination.sidecars` ; contrôle de l'arborescence qui refuse deux bibliothèques dans le même dossier NAS ou imbriquées.
- Visionneuse et téléchargement des fichiers de logs dans la page *Journal* ; routes `/api/settings*` et `/api/logs*`.
- Guide utilisateur et guide de l'arborescence et des journaux.

### Supprimé
- Les sources du wiki GitHub (`docs/wiki/`) et le workflow de synchronisation : la documentation vit dans `docs/` et dans le wiki Outline.

## [0.1.5] - 2026-12-21

### Corrigé
- `confirm-deletions` plantait dans un conteneur dont l'uid n'a pas d'entrée passwd (comptes de service Synology).
- `sharecellar restore` remonte désormais la version modifiée sur le NAS d'un fichier édité sur le NAS, comme l'interface web, au lieu de refuser.

## [0.1.4] - 2026-12-21

### Corrigé
- **Sécurité :** un fichier copié plus tôt (mode copie, ou passage interrompu) était supprimé sans revérifier les règles. Un dossier épinglé (« ne jamais archiver »), une rétention plus longue ou une étiquette Purview posée après la copie étaient ignorés au moment de la suppression. Les règles de décision sont maintenant réappliquées juste avant chaque suppression ; la copie du NAS est retirée et le fichier ignoré.

## [0.1.3] - 2026-12-21

### Corrigé
- **Sécurité :** un fichier extrait (verrouillé) dans SharePoint n'était jamais reconnu : Graph ne renvoie la facette `publication` ni dans le delta ni dans une lecture simple (constaté sur le premier vrai site de test). `get_item` la demande désormais explicitement, et l'étape de suppression revérifie juste avant de supprimer (la copie vérifiée sur le NAS est retirée et le fichier ignoré).

## [0.1.2] - 2026-12-21

### Ajouté
- Travail sur le NAS : les fichiers archivés modifiés sur place sont détectés (taille/date, puis empreinte), signalés « Modifié sur le NAS » et journalisés ; `nas_edits.mode` `manual` (remontée depuis l'interface) ou `auto` (remontée une fois le fichier laissé tranquille) ; les fichiers remontés gardent leur vraie date de dernière modification et la rétention repart de zéro. Restauration d'un dossier entier depuis l'interface (aperçu puis confirmation). Voir `docs/nas-edits.md`.
- `testdata` : arborescence plus riche (date de création antérieure à la modification, dossier de travail à épingler, doublons).

### Corrigé
- L'état « extrait » n'est pas signalé par le delta Graph (vérifié sur un vrai tenant) : le faux Graph se comporte désormais de la même façon et la revérification de l'archiveur est couverte par un test.

## [0.1.1] - 2026-12-21

### Corrigé
- Inventaire : la reconstruction des chemins était quadratique sur les grosses bibliothèques (un site de 180 000 éléments occupait un processeur pendant des heures après l'exploration). Les chemins sont maintenant calculés en temps linéaire ; tests de non-régression ajoutés.

## [0.1.0] - 2026-12-21

### Ajouté
- Journal permanent stocké à côté de l'archive (`<archive>/_ShareCellar/journal/`), avec des lignes d'événement pour les passages, changements de règles, connexions, arrêt d'urgence, confirmations et démarrages du service (avec la version) ; téléchargeable (`.log`, `.jsonl`) depuis l'interface.
- Interface web au style interne « Obsidian » (menu latéral, cartes à plat, Material Symbols, polices embarquées, thème clair/sombre).
- `docker-compose.autoupdate.yml` (Watchtower, activé par étiquette) et `docs/updates.md` (mises à jour automatiques, version figée, retour arrière).
- Script Entra : `-UseDeviceCode` et `-AccessToken` ; correction d'une variable qui masquait le paramètre `-Role`.
- Moteur d'archivage : inventaire par delta, machine à états reprenable par fichier (détecté → téléchargement → vérifié → stocké → supprimé → archivé), téléchargement en flux par plages, vérification quickXorHash, dépôt atomique avec métadonnées, suppression conditionnée à l'ETag, création du raccourci, restauration vérifiée.
- Modes `dry-run` (par défaut), `copy` (pilote) et `live`, avec double verrou et confirmation de la première suppression.
- Journal d'audit en ajout seul, chaîné par hachage (JSONL + version lisible) et `audit-verify`.
- CLI : `auth-check`, `sync`, `audit` (CSV + HTML), `plan`, `run`, `confirm-deletions`, `restore`, `status`, `stop`/`resume`, `user`, `serve`, `demo`, `testdata`.
- Interface web : explorateur en arbre avec statuts, épinglage (« ne jamais archiver »), rétention par dossier, archiver maintenant, restaurer, recherche dans le catalogue, journal, plan et autorisation, arrêt d'urgence. Réseau local uniquement, comptes locaux, aucun mot de passe par défaut.
- Image Docker (amd64 + arm64), exemples compose et config, GitHub Actions (tests, lint, contrôle de secrets, image, synchronisation du wiki), script PowerShell pour l'application Entra (accès en lecture seule par défaut).
- Faux Graph en mémoire et mode démonstration ; 65 tests automatisés dont la reprise après plantage.

### Pas encore validé
- Tout contre un vrai tenant (voir docs/testing.md) : comportement des raccourcis `.url`, `permanentDelete` sous `Sites.Selected`, accès à `retentionLabel`, égalité quickXorHash sur de vrais fichiers, effet sur le quota.
