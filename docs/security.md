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
| Réglages modifiés depuis l'interface web | Les sites, la rétention, la planification, les modifications NAS, le chemin des raccourcis, le mode, la façon de supprimer et le plafond par passage. L'application Entra, le certificat, les chemins et l'accès web restent dans `config.yaml` (monté en lecture seule). Chaque changement est inscrit au journal. Le droit `write` accordé dans Entra, site par site, reste une barrière que l'interface ne peut pas lever |
| Abus de l'interface web | Accès limité au LAN (403 hors réseaux privés), comptes locaux obligatoires (scrypt), pas de mot de passe par défaut, jeton de première configuration affiché uniquement dans le journal du conteneur, cookies signés HttpOnly SameSite=Strict + en-tête CSRF, limitation des tentatives de connexion, CSP stricte, pas de `innerHTML` pour du texte non fiable |
| Conteneur | Non-root, système de fichiers racine en lecture seule, `no-new-privileges`, toutes les capacités retirées (voir l'exemple compose) |

## Risques résiduels

- Un compte de l'interface web suffit à passer en réel : créez-en peu, avec des mots de passe forts. Gardez le droit Entra en `read` sur les sites qui ne doivent jamais être modifiés.
- Les alertes sortent du réseau : elles contiennent des nombres et le texte des erreurs (qui peut citer une adresse de site ou un chemin), jamais la liste des fichiers. Le mot de passe SMTP et le jeton ne sont pas chiffrés sur le NAS : protégez le dossier `/data` et ses sauvegardes.
- Le NAS devient la seule copie des fichiers archivés : **sauvegardez-le** (snapshots + Hyper Backup).
- Quiconque a le droit d'écriture sur le dossier `logs/` de l'archive peut altérer le journal (la chaîne le rend *détectable*, pas impossible).
- Les raccourcis utilisent SMB : protégez le partage avec de bonnes permissions NAS ; ce sont désormais votre contrôle d'accès.
- Les conservations légales sont invisibles pour Graph : ne pointez pas ShareCellar sur un site sous conservation légale.

Signalez les vulnérabilités comme décrit dans [SECURITY.md](../SECURITY.md).
