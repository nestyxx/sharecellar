# FAQ

**Supprime-t-il quelque chose au premier démarrage ?** Non. Le mode par défaut est `dry-run`. Supprimer exige `mode: live`, `safety.allow_deletions: true`, un plan relu et une confirmation explicite.

**Quelle date décide qu'un fichier est « ancien » ?** `lastModifiedDateTime` uniquement, jamais la date d'accès. Modifier un fichier remet son compteur à zéro.

**Où vont les fichiers ?** Dans le dossier NAS choisi, un dossier par site, avec la même arborescence que SharePoint à l'intérieur (voir [layout-and-logs.md](layout-and-logs.md)). Les métadonnées (identifiants, URL, auteurs, dates, hash, liste des versions, résumé des permissions, étiquette) vont dans un dossier caché `.sharecellar/`. Les noms sont nettoyés pour SMB/ext4/Btrfs et normalisés en Unicode NFC ; les collisions reçoivent un suffixe ` [id]`.

**Que voient les utilisateurs dans SharePoint ?** Par défaut, un petit `<nom> (archivé).url` à l'ancien emplacement (même nom + un suffixe configurable, donc la recherche par nom le trouve encore). Un double-clic sur un poste Windows du réseau local/VPN ouvre le fichier depuis le NAS.

**Peut-on ne rien laisser dans SharePoint ?** Oui : désactivez *Laisser un raccourci dans SharePoint* (Paramètres, ou `stub.enabled: false`), pour tous les sites ou un par un (`sites[].shortcuts`). Les fichiers archivés se retrouvent sur le NAS ou dans le catalogue, d'où on les restaure. Les raccourcis déjà posés restent.

**Le raccourci fonctionne-t-il depuis le navigateur, Teams, un Mac ou un téléphone ?** Non : il pointe vers un chemin SMB. C'est le principal compromis de cette conception ; voir les limites dans le README.

**Le quota baisse-t-il vraiment ?** Avec `deletion_method: permanent`, oui (mesuré sur un site de test réel : immédiat), sauf si une politique de rétention garde une copie cachée. Avec `recycle_bin`, l'espace revient quand la corbeille se vide (≈ 93 jours). À mesurer dans la phase 4 de [testing.md](testing.md).

**Et si quelqu'un modifie un fichier pendant son archivage ?** La suppression est conditionnée à l'ETag relevé à la copie. S'il a changé, le fichier SharePoint est conservé, la copie du NAS est écartée et `skipped:modified_during_archive` est journalisé.

**Et si le NAS ou le conteneur plante en plein passage ?** L'état est dans SQLite après chaque étape. Relancez : il reprend (les téléchargements partiels continuent où ils s'étaient arrêtés, les hash sont recalculés).

**Comment tout arrêter maintenant ?** `sharecellar stop` ou l'arrêt d'urgence de l'interface (crée le fichier `STOP`). `sharecellar resume` l'efface.

**Comment annuler ?** Voir le tableau de retour arrière dans [synology.md](synology.md). `sharecellar restore <réf>` renvoie un fichier vérifié par hash et supprime son raccourci s'il y en a un.

**Faut-il être administrateur général ?** Une seule fois, pour accorder le consentement et le rôle par site. Le service en fonctionnement utilise une application à moindre privilège.

**Ça marche avec OneDrive ou Teams ?** Les fichiers Teams vivent dans la bibliothèque d'un site SharePoint : oui, si vous listez ce site/cette bibliothèque. OneDrive personnel est hors périmètre.

**Le journal est-il purgé un jour ?** Jamais par l'outil. C'est du texte brut dans `<archive>/logs/`.

**Peut-on archiver plusieurs sites SharePoint ?** Oui, depuis la page *Paramètres* ou `config.yaml` : chaque site a sa propre rétention et son dossier NAS.

**Peut-on changer les réglages sans toucher aux fichiers du NAS ?** Oui : sites, rétention, planification, mode de remontée, raccourcis (oui ou non) et leur chemin réseau se modifient dans l'interface web et s'appliquent aussitôt.
