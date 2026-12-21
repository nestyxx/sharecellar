# Architecture et décisions

*English version: [../architecture.md](../architecture.md)*

## Pile : Python 3.12 + FastAPI + httpx + SQLite

| Critère | Décision |
|---|---|
| Maintenabilité / contributions | Python est le langage le plus accessible pour les administrateurs et MSP qui voudront l'adapter. Une seule base de code pour le moteur, l'API et l'interface. |
| Performance sur un petit NAS | Le travail est limité par le réseau et le disque, pas par le processeur. `httpx` en flux, téléchargements par plages et un quickXorHash par blocs (XOR sur grands entiers, vitesse quasi C) suffisent. |
| Taille de l'image | `python:3.12-slim` + quelques wheels ≈ 150 Mo. Plus gros qu'un binaire Go, sans importance sur un NAS. Multi-architecture (amd64 + arm64) via buildx. |
| État | SQLite en mode WAL avec `synchronous=FULL` : chaque transition d'état est durable avant l'effet de bord suivant. |
| Interface | Une page en JS natif, sans étape de build, sans CDN, CSP stricte. Le texte non fiable (noms de fichiers) ne passe que par `textContent`. L'API REST est séparée du moteur : l'interface est remplaçable. |
| Accès Graph | Microsoft Graph direct avec MSAL (certificat ou secret). Pas de rclone : il nous faut le delta, les ETags, `If-Match`, les étiquettes de rétention, la suppression définitive. |

## Modules

```
sharecellar/
  config.py       YAML → pydantic (erreurs lisibles)          graph/api.py     la surface Graph utilisée par le moteur
                  + surcouche /data/settings.yaml             graph/client.py  HTTP réel (reprises, garde lecture seule, lectures par plages)
  db.py           schéma SQLite                               graph/auth.py    client credentials Entra
  auditlog.py     journaux lisibles + journal chaîné          testing/         FakeGraph en mémoire + démo
  quickxorhash.py QuickXorHash en flux                        service.py       ordonnanceur, file de tâches, verrou de passage
  engine/inventory.py  parcours delta → inventaire local      web/             API REST + interface statique + API des paramètres
  engine/planner.py    règles, épinglages, candidats, plan    cli.py           commandes
  engine/archiver.py   machine à états par fichier
  engine/restore.py    restauration vérifiée
```

## Machine à états par fichier

```
detected → downloading → verified → stored → deleted → archived
              │             │         │         └─ raccourci manquant ? recréé à la reprise
              │             │         └─ mode copy / suppressions non confirmées : reste ici, copie conservée
              └ hash différent → retour à detected (fichier temporaire écarté, rien supprimé)
skipped (raison, réexaminé après 7 jours ou quand le fichier change) · failed (après 5 essais)
```

Chaque flèche est validée en SQLite *avant* l'effet de bord suivant et chaque étape est idempotente : on peut tuer le processus n'importe où et relancer. La suite de tests simule des plantages en plein téléchargement, entre la suppression et le raccourci, et entre le déplacement et le fichier de métadonnées.

## Où les hypothèses du prompt d'origine ont été affinées

1. **Le delta ne filtre pas par âge.** Le delta rapporte des *changements* ; un fichier qui vieillit simplement ne réapparaît jamais. Le premier parcours delta construit donc un inventaire complet, les suivants le tiennent à jour, et l'éligibilité (`lastModifiedDateTime` plus ancienne que la rétention) est calculée localement à chaque passage.
2. **Le delta omet `parentReference.path`.** Les chemins sont reconstruits à partir des identifiants parents (SQL récursif) après chaque parcours.
3. **Purview.** Les étiquettes de rétention se lisent par élément (`/retentionLabel`) ; les conservations légales (eDiscovery) ne sont pas exposées par Graph. Étiquette illisible ⇒ fichier ignoré par défaut.
4. **Corbeille.** `permanentDelete` contourne la corbeille, mais une politique de rétention peut garder une copie cachée (bibliothèque de conservation) qui compte dans le quota. À mesurer sur un vrai tenant.
5. **Ordre des opérations.** Comme spécifié : suppression, puis raccourci. Le raccourci est recréé à la reprise si le processus est mort entre les deux. La suppression est conditionnée à l'ETag copié.
6. **Le mode `copy`** a été ajouté entre `dry-run` et `live` : copie + vérification vers le NAS pendant que SharePoint n'est jamais écrit (le client est en lecture seule). Il permet de valider avec des données réelles avant de faire confiance aux suppressions.
7. **Arborescence plate.** Les fichiers sont écrits à la racine du dossier d'archive (un dossier de plus seulement avec plusieurs sites/bibliothèques), les journaux dans `logs/`, les métadonnées et fichiers temporaires dans `.sharecellar/` : le dossier ne contient que ce que les utilisateurs reconnaissent.

## Faits Graph sur lesquels s'appuie le code

| Fait | Utilisé pour | État |
|---|---|---|
| `quickXorHash` présent dans `file.hashes` pour les fichiers SharePoint | vérification | **confirmé** sur un vrai tenant : notre valeur égale celle de SharePoint |
| Le delta renvoie `eTag`, `lastModifiedDateTime`, `file.hashes`, `parentReference.id` | inventaire | selon la doc |
| `publication.level = checkout` pour les fichiers extraits | exclusion | **confirmé**, mais Graph ne le renvoie qu'avec un `$select=id,publication` explicite (delta et GET simple l'omettent) — le code le demande et le revérifie juste avant de supprimer |
| `GET …/retentionLabel` lisible avec `Sites.Selected` | exclusion | à confirmer |
| `POST …/permanentDelete` autorisé avec le rôle `write` | suppression | **confirmé** ; le quota baisse aussitôt et la corbeille reste vide |
| Fichiers `.url` acceptés et synchronisés dans une bibliothèque | raccourcis | à confirmer (phase 0) |
