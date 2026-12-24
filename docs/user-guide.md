# Guide utilisateur — l'interface web ShareCellar

Pour les personnes qui utilisent l'interface chez le client.

## 1. À quoi ça sert ?

SharePoint garde vos documents de travail. Ceux que **plus personne n'a modifiés depuis plusieurs années** (3 ans par défaut)
sont déplacés automatiquement, de nuit, vers le serveur de stockage de votre entreprise (le NAS). À la place du fichier,
SharePoint peut garder un petit **raccourci** qui porte le même nom suivi de « (archivé) » (réglable). L'interface vous permet de **garder la
main** : « ce dossier, on ne l'archive jamais », retrouver un fichier archivé, le remettre dans SharePoint, régler les paramètres.

## 2. Se connecter

Depuis un poste **du réseau de l'entreprise** (ou en VPN), ouvrez l'adresse fournie par votre prestataire, par exemple
`http://nas-client:8080`. Il n'existe **aucun compte par défaut** : demandez la création du vôtre à votre administrateur
(mot de passe de 12 caractères minimum). L'interface n'est **pas accessible depuis Internet**, c'est voulu. En bas à gauche :
*Paramètres*, *Replier le menu*, changement de mot de passe (cliquez sur votre nom), déconnexion.

## 3. Le bandeau de mode (Vue d'ensemble)

**Simulation** : rien n'est copié ni supprimé · **Copie** : fichiers copiés et vérifiés sur le NAS, SharePoint intact ·
**Réel** : les fichiers vérifiés sont supprimés de SharePoint (avec ou sans raccourci, selon le réglage).

**Alertes.** Sous le bouton d'arrêt d'urgence, la *Vue d'ensemble* signale le dernier passage en échec ou arrêté avant la fin (et l'inventaire en erreur), jusqu'à ce qu'un passage réussisse ; ensuite une ligne discrète le rappelle pendant 30 jours. Elle prévient aussi 60 jours avant l'expiration du certificat d'accès à Microsoft 365 ([renouvellement](entra-setup.md#renouveler-le-certificat)). Pour être prévenu sans ouvrir l'application, voir [Les alertes](#les-alertes).

## 4. Les pages

| Page | Ce qu'on y fait |
|---|---|
| **Vue d'ensemble** | Mode, fichiers archivés, espace libéré, prochain passage, travail fait sur le NAS, une carte par site SharePoint (dossier du NAS, rétention, quota), derniers passages. Boutons : *Lancer maintenant*, *Actualiser l'inventaire*, *Arrêt d'urgence* |
| **Explorateur** | Parcourir une bibliothèque (*Arborescence*) ou voir la liste des seuls fichiers qui peuvent partir (*Archivables*). *Anciens depuis plus de* : le réglage en place, ou 1 à 5 ans pour voir ce que donnerait une autre durée (aucune règle n'est modifiée). Statut de chaque élément : **actif** (la flèche indique quand il deviendra archivable), **archivable**, **non archivé**, **archivé**. La **case à cocher** décide de ce qui est archivé (voir plus bas). Clic droit ou `⋯` : *Archiver* / *Ne pas archiver*, *Rétention personnalisée…*, *Archiver maintenant*, *Restaurer*, *Remonter le dossier…*, *Ouvrir dans SharePoint* |
| **Catalogue** | Tous les fichiers connus de ShareCellar. Filtres : archivés, **modifiés sur le NAS**, copiés, en échec, ignorés. Recherche par nom ou chemin. *Restaurer*, *Remonter la version du NAS*, *Réessayer* |
| **Journal** | *Journal* : toutes les actions, filtrables. *Passages* : une ligne par passage. *Fichiers de logs* : les fichiers texte stockés sur le NAS (`logs/`), à afficher ou télécharger. *Vérifier l'intégrité* prouve que le journal n'a pas été modifié |
| **Règles** | Vos choix (archiver ou non) et rétentions par dossier ; export en YAML |
| **Plan & autorisation** | Ce qui serait archivé au prochain passage. Les suppressions dans SharePoint restent **bloquées** tant qu'un administrateur ne les a pas autorisées ici (mot de passe demandé) |
| **Paramètres** | Voir ci-dessous |

## 5. Les paramètres

- **Sites SharePoint** : la liste des sites archivés avec leurs bibliothèques, le dossier du NAS, la rétention et le dernier
  inventaire. *Ajouter un site SharePoint* → coller l'adresse → *Rechercher le site* → cocher les bibliothèques, choisir le dossier du NAS
  (au nom du site, ou un autre nom) et la rétention → l'aperçu affiche le chemin exact sur le NAS → *Enregistrer*. Un interrupteur met un
  site en pause ; *Modifier* le change ; la corbeille le retire de la configuration (impossible tant qu'il contient des fichiers archivés).
- **Général** : rétention par défaut, planification (quotidienne, hebdomadaire ou expression cron), que faire quand un fichier est modifié
  sur le NAS (remontée manuelle ou automatique), *Laisser un raccourci dans SharePoint* (oui ou non, modifiable aussi site par
  site) et chemin réseau utilisé dans les raccourcis (`\\NAS\archives`).
- **Alertes** : être prévenu sans ouvrir l'application, voir [Les alertes](#les-alertes).
- **Mode et sécurité** : **Simulation**, **Copie** ou **Réel**. En Réel on choisit la suppression (vers la corbeille ou définitive) et le maximum
  par passage ; le mot de passe est demandé et le plan doit être relu avant la première suppression. Si le conteneur impose la simulation
  (`SHARECELLAR_FORCE_DRY_RUN`), seul ce mode est proposé. La **restauration** écrit dans SharePoint : elle n'est possible qu'en Réel.
  La carte *Stockage* rappelle les dossiers fixés à l'installation.
- **Connexion** : la liaison avec Microsoft 365. À la première installation, un assistant génère le certificat, indique quoi faire dans Entra
  et n'active la connexion qu'après un test réussi ; le tenant et l'application sont ensuite verrouillés. On y teste la connexion
  (sites, bibliothèques, droits) et on renouvelle le certificat. Voir [entra-setup.md](entra-setup.md).

Tout ce qui est enregistré ici s'applique immédiatement, sans redémarrage. Voir [layout-and-logs.md](layout-and-logs.md).

### Les alertes

*Paramètres → Alertes*. Deux canaux, activables séparément :

- **E-mail (SMTP)** : serveur, port, chiffrement (STARTTLS ou SSL), compte et mot de passe, expéditeur, destinataires.
- **ntfy** : une notification sur le téléphone. Indiquez le serveur (le vôtre ou `https://ntfy.sh`), un sujet, et un jeton si le serveur en demande un. Sur un serveur public, toute personne qui connaît le sujet lit les messages.

Dès qu'un canal est activé, un message part quand un passage échoue, s'arrête avant la fin ou se termine avec des erreurs, quand il ne peut pas démarrer, quand un inventaire échoue, quand un passage a été interrompu par un redémarrage, et à l'approche de l'expiration du certificat. L'arrêt d'urgence et le maximum de suppressions par passage sont des arrêts voulus : ils n'envoient rien.

Le **rapport quotidien** résume les dernières 24 heures à l'heure choisie (heure du conteneur, variable `TZ`). C'est aussi le seul moyen de remarquer un NAS éteint : un appareil arrêté ne peut rien signaler, mais le rapport cesse d'arriver.

*Enregistrer et envoyer un test* vérifie le réglage tout de suite. Les messages contiennent des nombres et le texte des erreurs, jamais la liste des fichiers. Le champ *Nom de cette installation* distingue les clients les uns des autres.

> **Boîte Microsoft 365** : Microsoft désactive par défaut l'envoi SMTP par mot de passe à partir de fin janvier 2027 ([annonce](https://techcommunity.microsoft.com/blog/Exchange/updated-exchange-online-smtp-auth-basic-authentication-deprecation-timeline/4489835)). Préférez un relais SMTP (celui de l'hébergeur de messagerie ou un service d'envoi).

### Choisir ce qui est archivé

Tout se fait dans l'**Explorateur**. **Cochez** ce qui doit être archivé, **décochez** ce qui doit rester dans SharePoint : un dossier, un fichier, ou la bibliothèque entière (première ligne). La réponse vaut pour tout ce qui est à l'intérieur ; vous pouvez ensuite y faire des exceptions, et le dossier s'affiche alors **en partie**. La première ligne indique combien de fichiers seraient archivés aujourd'hui.

Un site ajouté depuis l'interface n'archive **rien** tant que rien n'est coché. La rétention et les exclusions, réglées dans les Paramètres, s'appliquent ensuite à ce qui est coché. Cocher du nouveau après avoir autorisé les suppressions redemande la relecture du plan. Les pastilles orange comptent les fichiers anciens qui partiraient, les grises ceux qui sont anciens mais non cochés.

### Les corbeilles SharePoint

La **Vue d'ensemble** donne, pour chaque site, un accès direct à la **corbeille du site** et à la **corbeille de 2e niveau** (réservée aux administrateurs du site). Ce sont de simples liens : ShareCellar ne vide jamais une corbeille. Les vider libère de la place, mais ce qui en sort n'est plus récupérable depuis SharePoint : assurez-vous que l'archive du NAS est sauvegardée.

## 6. Retrouver et ouvrir un fichier archivé

**Avec raccourci** : dans SharePoint, cherchez le nom puis **double-cliquez** sur `Nom du fichier (archivé).url` : le fichier s'ouvre depuis le NAS —
**sur un poste Windows relié au réseau de l'entreprise ou au VPN uniquement** (pas depuis le navigateur seul, Teams, un Mac ou un
téléphone). **Sans raccourci**, rien ne reste dans SharePoint : passez par le Catalogue ou par le NAS. Dans ShareCellar : **Catalogue**, recherche par nom ou chemin, **Restaurer** pour le remettre dans SharePoint. Vous pouvez
aussi parcourir `\\NAS\archives` directement : les fichiers y sont, dans leurs dossiers d'origine. Le contenu archivé n'est plus trouvé par
la recherche SharePoint ni par Copilot.

## 7. Bonnes pratiques

- Épinglez les **dossiers de travail** et ceux soumis à une **obligation de conservation** avant le passage en mode LIVE.
- Ne renommez pas et ne déplacez pas les raccourcis `(archivé).url`.
- Un fichier modifié sur le NAS ? ShareCellar le détecte (*Catalogue → Modifiés sur le NAS*) et le remonte, voir [nas-edits.md](nas-edits.md).
- Un fichier « en échec » ? *Catalogue → En échec → Réessayer*, ou contactez votre prestataire avec le numéro du passage. Le détail est dans `logs/runs/`.
