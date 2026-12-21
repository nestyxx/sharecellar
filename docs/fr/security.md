# Modèle de sécurité

*English version: [../security.md](../security.md)*

## Ce que ShareCellar peut faire, et comment c'est contenu

| Risque | Contrôle |
|---|---|
| Mauvais site touché | Seuls les sites et bibliothèques listés dans la configuration ; `Sites.Selected` limite l'application aux sites accordés ; `auth-check` signale les rôles larges `Sites.*.All` |
| Suppression accidentelle | `dry-run` par défaut ; le client HTTP rejette les appels non-GET hors `live` + `allow_deletions` ; verrou de première suppression avec relecture du plan et mot de passe ; `max_deletions_per_run` ; arrêt d'urgence ; disjoncteur sur le taux d'erreurs |
| Suppression d'une copie non vérifiée | Taille + quickXorHash identiques ; suppression conditionnelle `If-Match` |
| Archive corrompue à la restauration | Le fichier archivé est re-haché avant l'envoi ; le hash du fichier envoyé est contrôlé avant la suppression du raccourci |
| Secrets dans les journaux | Jetons et secrets ne sont jamais journalisés ; le texte des erreurs Graph est tronqué ; les secrets ne viennent que de fichiers/variables d'environnement, jamais du YAML |
| Falsification du journal | Journal chaîné par hash, `audit-verify` ; jamais tourné ni purgé par l'outil |
| Réglages modifiés depuis l'interface web | Uniquement les sites, la rétention par défaut, la planification, le comportement face aux modifications NAS et le chemin des raccourcis ; le mode, les garde-fous de suppression, l'authentification et les chemins sont lus dans `config.yaml` (monté en lecture seule) et ne peuvent pas être changés depuis l'interface. Chaque changement est inscrit au journal |
| Abus de l'interface web | Accès limité au LAN (403 hors réseaux privés), comptes locaux obligatoires (scrypt), pas de mot de passe par défaut, jeton de première configuration affiché uniquement dans le journal du conteneur, cookies signés HttpOnly SameSite=Strict + en-tête CSRF, limitation des tentatives de connexion, CSP stricte, pas de `innerHTML` pour du texte non fiable |
| Conteneur | Non-root, système de fichiers racine en lecture seule, `no-new-privileges`, toutes les capacités retirées (voir l'exemple compose) |

## Risques résiduels

- Le NAS devient la seule copie des fichiers archivés : **sauvegardez-le** (snapshots + Hyper Backup).
- Quiconque a le droit d'écriture sur le dossier `logs/` de l'archive peut altérer le journal (la chaîne le rend *détectable*, pas impossible).
- Les raccourcis utilisent SMB : protégez le partage avec de bonnes permissions NAS ; ce sont désormais votre contrôle d'accès.
- Les conservations légales sont invisibles pour Graph : ne pointez pas ShareCellar sur un site sous conservation légale.

Signalez les vulnérabilités comme décrit dans [SECURITY.md](../../SECURITY.md).
