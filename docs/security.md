# Modèle de sécurité

## Ce que ShareCellar peut faire, et comment c'est contenu

| Risque | Contrôle |
|---|---|
| Mauvais site touché | Seuls les sites et bibliothèques listés dans la configuration ; `Sites.Selected` limite l'application aux sites accordés ; `auth-check` signale les rôles larges `Sites.*.All` |
| Suppression accidentelle | `dry-run` par défaut ; passer en réel depuis l'interface demande le mot de passe et annule l'autorisation précédente ; `SHARECELLAR_FORCE_DRY_RUN` l'interdit ; le client HTTP rejette les appels non-GET hors `live` + `allow_deletions` ; verrou de première suppression avec relecture du plan et mot de passe ; `max_deletions_per_run` ; arrêt d'urgence ; disjoncteur sur le taux d'erreurs |
| Suppression d'une copie non vérifiée | Taille + quickXorHash identiques ; suppression conditionnelle `If-Match` |
| Archive corrompue à la restauration | Le fichier archivé est re-haché avant l'envoi ; le hash du fichier envoyé est contrôlé avant la suppression du raccourci |
| Secrets dans les journaux | Jetons et secrets ne sont jamais journalisés ; le texte des erreurs Graph est tronqué ; les secrets ne viennent que de fichiers/variables d'environnement, jamais du YAML (sauf ceux des alertes, ligne suivante) |
| Secrets des alertes | Le mot de passe SMTP et le jeton ntfy, saisis dans l'interface, sont écrits dans `/data/notifications.json` (lisible par le seul compte du conteneur). Ils ne sont jamais renvoyés au navigateur, et changer de serveur oblige à les ressaisir. Utilisez un compte d'envoi dédié, sans autre droit |
| Falsification du journal | Journal chaîné par hash, `audit-verify` ; jamais tourné ni purgé par l'outil |
| Réglages modifiés depuis l'interface web | Les sites, la rétention, la planification, les modifications NAS, le chemin des raccourcis, le mode, la façon de supprimer et le plafond par passage. Les chemins et l'accès web restent dans `config.yaml` (monté en lecture seule), comme l'application Entra quand elle y est déclarée. Chaque changement est inscrit au journal. Le droit `write` accordé dans Entra, site par site, reste une barrière que l'interface ne peut pas lever |
| Connexion Microsoft 365 détournée depuis l'interface | Si `config.yaml` la déclare, l'interface ne peut que la tester. Sinon, tenant et application se choisissent **une seule fois** ; ensuite seul le certificat se remplace, et seulement par un certificat que Microsoft accepte pour la même application. Mot de passe redemandé à chaque écriture ; la première activation revient en simulation et annule l'autorisation de supprimer. Aucune route ne renvoie ni n'importe une clé privée. `authority_host` et `graph_base_url` ne sont jamais modifiables depuis l'interface |
| Abus de l'interface web | Accès limité au LAN (403 hors réseaux privés), comptes locaux obligatoires (scrypt), pas de mot de passe par défaut, jeton de première configuration affiché uniquement dans le journal du conteneur, cookies signés HttpOnly SameSite=Strict + en-tête CSRF, limitation des tentatives de connexion, CSP stricte, pas de `innerHTML` pour du texte non fiable |
| Conteneur | Non-root, système de fichiers racine en lecture seule, `no-new-privileges`, toutes les capacités retirées (voir l'exemple compose) |

## Risques résiduels

- **Connexion réglée par l'assistant : la clé privée est dans `/data/identity/`**, non chiffrée (comme un `key.pem` dans `/config`), et `/data` se sauvegarde. Chiffrez la sauvegarde ou excluez ce dossier : après une restauration sans lui, on génère un nouveau certificat (`identity reset`, puis l'assistant). Contrairement à `/config`, le conteneur peut écrire dans ce dossier.
- **Sans HTTPS**, quelqu'un sur le réseau local pourrait remplacer le certificat au moment du téléchargement par le sien, et obtenir les accès de l'application. Comparez l'empreinte affichée par Entra avec celle du journal du conteneur, ou servez l'interface en HTTPS.
- Un compte de l'interface web suffit à passer en réel : créez-en peu, avec des mots de passe forts. Gardez le droit Entra en `read` sur les sites qui ne doivent jamais être modifiés.
- Les alertes sortent du réseau : elles contiennent des nombres et le texte des erreurs (qui peut citer une adresse de site ou un chemin), jamais la liste des fichiers. Le mot de passe SMTP et le jeton ne sont pas chiffrés sur le NAS : protégez le dossier `/data` et ses sauvegardes.
- Le NAS devient la seule copie des fichiers archivés : **sauvegardez-le** (snapshots + Hyper Backup).
- Quiconque a le droit d'écriture sur le dossier `logs/` de l'archive peut altérer le journal (la chaîne le rend *détectable*, pas impossible).
- Les raccourcis utilisent SMB : protégez le partage avec de bonnes permissions NAS ; ce sont désormais votre contrôle d'accès.
- Les conservations légales sont invisibles pour Graph : ne pointez pas ShareCellar sur un site sous conservation légale.

Signalez les vulnérabilités comme décrit dans [SECURITY.md](../SECURITY.md).
