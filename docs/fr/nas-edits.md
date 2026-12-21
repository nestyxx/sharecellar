# Travailler sur les fichiers archivés (sur le NAS)

*English version: [../nas-edits.md](../nas-edits.md)*

SharePoint sert au travail d'aujourd'hui ; le NAS garde ce que personne n'a touché depuis des années. Il arrive pourtant qu'il faille ouvrir un vieux fichier et le
modifier. Le raccourci (`nom (archivé).url`) ouvre le fichier **sur le NAS**, par le réseau local ou le VPN, et il peut y être modifié. ShareCellar en tient compte au lieu de s'y opposer.

## Ce que fait ShareCellar

Toutes les `scan_minutes` (15 par défaut) il compare chaque fichier archivé au catalogue : taille et date d'abord, le hash seulement quand elles diffèrent (une grosse
archive coûte donc quelques `stat`, pas une relecture complète).

| Situation | Ce qui se passe |
|---|---|
| Intact | rien |
| Seule la date a changé (copié, « touché »), même contenu | ignoré |
| **Contenu modifié sur le NAS** | signalé **« Modifié sur le NAS »** (interface web, compteur de la vue d'ensemble) et journalisé (`nas_modified`) |
| Modification annulée (même contenu de nouveau) | signalement retiré |
| Fichier supprimé ou renommé sur le NAS | signalé « Introuvable sur le NAS » (`nas_missing`) ; rien de destructif n'est fait |

L'analyse n'écrit jamais dans SharePoint.

## Deux façons de le remonter (réglage `nas_edits.mode`)

```yaml
nas_edits:
  mode: manual        # manual (défaut) | auto
  settle_minutes: 30  # auto : combien de temps le fichier doit rester tranquille avant de remonter
  scan_minutes: 15
```

- **`manual`** : le fichier reste sur le NAS, signalé. Quelqu'un clique **Remonter la version du NAS** dans le *Catalogue* (filtre « Modifiés sur le NAS »). La version modifiée est
  envoyée à son emplacement d'origine, vérifiée par hash, datée de sa vraie dernière modification, et le raccourci est supprimé.
- **`auto`** : quand un fichier est resté tranquille `settle_minutes` (un document encore ouvert dans Word n'est donc pas envoyé à moitié), il remonte tout seul. Il est de nouveau actif, il a sa
  place dans SharePoint. Le compteur de rétention repart : il ne sera archivé de nouveau qu'après une rétention complète sans modification.

Dans les deux modes la règle est celle de toute restauration : l'envoi est vérifié (taille + quickXorHash) avant la suppression du raccourci ; si l'emplacement d'origine contient déjà un fichier différent,
rien n'est écrasé (l'erreur s'affiche dans le catalogue ; le mode auto abandonne après 3 essais et laisse la décision à une personne). La remontée exige le mode `live` avec `safety.allow_deletions: true` (elle supprime le raccourci).

## Remonter tout un dossier

*Explorateur → ⋯ → Remonter le dossier…* indique combien de fichiers archivés et combien d'octets sont concernés (et combien ont été modifiés sur le NAS), puis demande confirmation. Les fichiers modifiés sur le NAS
remontent **tels que modifiés**. Au-delà de 5 000 fichiers, il faut restaurer par morceaux.

## Droits sur le NAS

Les personnes qui doivent pouvoir modifier des fichiers archivés ont besoin du droit d'**écriture** sur le partage d'archive (le raccourci ouvre le fichier sur place). Tout le reste du partage s'applique
toujours : sauvegardez-le, et gardez les dossiers `logs/` et `.sharecellar/` modifiables par le seul compte de service (en lecture seule pour les autres).
