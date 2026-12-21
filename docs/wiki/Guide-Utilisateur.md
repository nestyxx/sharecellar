# Guide utilisateur — l'interface web ShareCellar

*Pour les personnes qui utilisent l'interface chez le client. English version: [User guide](User-Guide).*

## 1. À quoi ça sert ?

SharePoint garde vos documents de travail. Ceux que **plus personne n'a modifiés depuis plusieurs années** (3 ans par défaut) sont déplacés automatiquement, de nuit, vers le serveur de stockage de votre entreprise (le NAS). À la place du fichier, SharePoint garde un petit **raccourci** qui porte le même nom suivi de « (archivé) ».

L'interface ShareCellar vous permet de **garder la main** : dire « ce dossier, on ne l'archive jamais », chercher un fichier archivé, le remettre dans SharePoint.

## 2. Se connecter

1. Depuis un poste **du réseau de l'entreprise** (ou en VPN), ouvrez l'adresse fournie par votre prestataire, par exemple `http://nas-client:8080`.
2. Saisissez votre identifiant et votre mot de passe (12 caractères minimum). Il n'existe **aucun compte par défaut** : demandez la création de votre compte à votre administrateur.
3. En haut à droite : choix de la langue (FR/EN), changement de mot de passe (cliquez sur votre nom), déconnexion.

L'interface n'est **pas accessible depuis Internet**, c'est voulu.

## 3. Le bandeau de mode

| Mode | Signification |
|---|---|
| **DRY-RUN** (vert) | Simulation. Rien n'est copié ni supprimé. Vous voyez ce qui *serait* archivé. |
| **COPY** (orange) | Pilote. Les fichiers sont copiés et vérifiés sur le NAS ; SharePoint n'est jamais modifié. |
| **LIVE** (rouge) | Les fichiers vérifiés sont supprimés de SharePoint et remplacés par un raccourci. |

## 4. L'explorateur

Menu **Explorateur** : choisissez la bibliothèque, puis dépliez les dossiers avec ▸. Pour chaque élément :

| Statut | Sens |
|---|---|
| **actif** | Modifié récemment. La date d'échéance (→ jj/mm/aaaa) indique quand il deviendra archivable. |
| **archivable** | Assez ancien : il sera archivé au prochain passage de nuit (sauf s'il est exclu). |
| **épinglé** | Ne sera **jamais** archivé (hérité par tout ce que contient le dossier). |
| **archivé** | Déjà sur le NAS. Il ne reste dans SharePoint que le raccourci. |

Pour un dossier, le texte gris indique le nombre de fichiers anciens qu'il contient et leur volume.

## 5. Les actions (clic droit ou bouton ⋯)

- **Ne jamais archiver** — pour un dossier de travail courant, un modèle de référence, un dossier sensible. S'applique à tous les sous-dossiers. **Retirer l'épinglage** annule.
- **Rétention personnalisée…** (dossiers) — par exemple `10y` pour la comptabilité, `18m`, `90d`. Plus prioritaire que le réglage général.
- **Archiver maintenant** (fichiers) — sans attendre la nuit. En mode simulation, l'action est seulement enregistrée.
- **Restaurer** (fichiers archivés) — remet le fichier dans SharePoint à son emplacement d'origine, vérifié bit à bit, et supprime le raccourci.
- **Ouvrir dans SharePoint**.

L'action est mise en file d'attente ; le résultat apparaît dans *Vue d'ensemble → Actions demandées*.

## 6. Retrouver et ouvrir un fichier archivé

- **Dans SharePoint** : cherchez le nom, vous trouvez `Nom du fichier (archivé).url`. **Double-cliquez** : le fichier s'ouvre depuis le NAS.
- Cela fonctionne **sur un poste Windows relié au réseau de l'entreprise ou au VPN**. Pas depuis le navigateur seul, Teams, un Mac ou un téléphone.
- **Dans ShareCellar** : menu **Catalogue**, saisissez une partie du nom ou du chemin ; bouton **Restaurer** pour le remettre dans SharePoint.

Le contenu des fichiers archivés n'est plus trouvé par la recherche SharePoint ni par Copilot.

## 7. Les autres pages

- **Vue d'ensemble** : fichiers archivés, espace libéré, économie estimée, prochain passage, état des bibliothèques, derniers passages.
- **Journal** : trace permanente de chaque action (détecté, copié, vérifié, supprimé, raccourci créé, restauré, erreur). Le bouton *Vérifier l'intégrité* prouve qu'il n'a pas été modifié.
- **Règles** : vos épinglages et rétentions ; export en YAML.
- **Plan & autorisation** : ce qui serait archivé au prochain passage. Les suppressions dans SharePoint restent **bloquées** tant qu'un administrateur ne les a pas autorisées ici (mot de passe demandé).
- **Arrêt d'urgence** (Vue d'ensemble) : stoppe immédiatement tout traitement. À utiliser au moindre doute ; « Lever l'arrêt d'urgence » relance.

## 8. Bonnes pratiques

- Épinglez les **dossiers de travail** et ceux soumis à une **obligation de conservation** avant le passage en mode LIVE.
- Ne renommez pas et ne déplacez pas les raccourcis `(archivé).url` : ils servent à relier le fichier à son archive.
- Une erreur ou un fichier « en échec » ? Menu **Catalogue**, filtre *failed*, bouton **Réessayer**, ou contactez votre prestataire avec le numéro du passage.

## 9. Qui contacter ?

Votre prestataire informatique. Précisez : la date/heure, le nom du fichier, le message affiché.
