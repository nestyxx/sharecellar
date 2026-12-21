# ShareCellar

> SharePoint reste l'outil de travail. Ce que plus personne ne touche part dans la « cave » : le NAS que vous avez déjà payé.

ShareCellar est un service Docker auto-hébergé qui archive vers le NAS (Synology en priorité) les fichiers SharePoint **non modifiés depuis N ans**, **vérifie la copie par hash**, supprime le fichier de SharePoint pour libérer du quota, laisse un **raccourci** à sa place et tient un **journal d'audit permanent**. Une petite **interface web, accessible uniquement en LAN**, permet d'épingler des dossiers (« ne jamais archiver »), de définir une rétention personnalisée, de chercher dans l'archive et de restaurer.

[English](README.md) · [Documentation](docs/) · [Wiki](https://github.com/nestyxx/sharecellar/wiki) · Licence : Apache-2.0

> **État : v0.1 — pré-version.** Moteur, CLI, interface web et tests sont en place et éprouvés contre un double Microsoft Graph en mémoire (61 tests automatisés, dont la reprise après plantage). **Pas encore validé sur un vrai tenant** : voir [docs/testing.md](docs/testing.md). Démarrez toujours en `dry-run`.

## Pourquoi

Les TPE/PME et mairies qui basculent tout sur SharePoint dépassent le quota du tenant (1 To + 10 Go par licence) ; le stockage supplémentaire Microsoft est facturé au Go et par mois. La plupart ont déjà un NAS dont le stockage est payé. ShareCellar l'utilise comme cold storage.

## Fonctionnement

```
Bibliothèque SharePoint ──delta──▶ inventaire local (SQLite) ──ancienneté ≥ rétention──▶ candidats
   candidat : téléchargement (par plages, reprenable) ─▶ vérif. taille + quickXorHash ─▶ déplacement atomique sur le NAS + JSON sidecar
              ─▶ suppression dans SharePoint (conditionnelle à l'ETag) ─▶ raccourci « … (archivé).url »
   chaque étape : persistée en SQLite (reprise après un arrêt quelconque) + une ligne dans le journal d'audit
```

Sécurité, en couches :

| Couche | Rôle |
|---|---|
| **Mode** | `dry-run` (défaut) → `copy` (pilote : copie + vérification, SharePoint jamais touché) → `live` |
| **Deux clés** | `live` exige aussi `safety.allow_deletions: true` ; le client HTTP lui-même refuse tout appel non-GET sinon |
| **Verrou de première suppression** | Les suppressions restent bloquées tant que vous n'avez pas relu un `plan` puis lancé `confirm-deletions <id>` (ou confirmé dans l'interface avec votre mot de passe) |
| **Copie vérifiée** | Taille + quickXorHash identiques ; en cas d'écart, rien n'est supprimé |
| **Suppression conditionnelle** | `If-Match: <ETag>` : un fichier modifié entre-temps est conservé |
| **Garde-fous** | `max_deletions_per_run`, coupe-circuit sur le taux d'erreurs, fichier d'arrêt d'urgence (`STOP`) |
| **Exclusions** | globs, fichiers extraits, chemins épinglés, étiquettes de rétention Purview (illisible ⇒ ignoré), raccourcis existants |
| **Droits** | App Entra en `Sites.Selected`, rôle `read` par site pendant les tests (techniquement incapable d'écrire) |
| **Audit** | JSONL en ajout seul + journal lisible, chaîné par hash : toute altération est détectable (`audit-verify`) |

## Aperçu sans tenant

```bash
pip install .            # Python ≥ 3.11
sharecellar demo         # faux SharePoint + vrai moteur et vraie interface → http://127.0.0.1:8080
```

## Installation sur un NAS

1. Créer l'app Entra et lui donner un accès **en lecture** à **un seul site de test** — [docs/entra-setup.md](docs/entra-setup.md) (script : `scripts/New-ShareCellarApp.ps1`).
2. Déployer le conteneur avec Container Manager — [docs/synology.md](docs/synology.md) (`docker-compose.example.yml`, `config.example.yaml`).
3. `sharecellar auth-check`, puis `sharecellar audit` (rapport en lecture seule : volume archivable par tranche d'âge).
4. `sharecellar plan` → `run` en `dry-run` → `copy` → `live`. Suivre le protocole de [docs/testing.md](docs/testing.md).
5. Créer un utilisateur de l'interface : `docker exec -it sharecellar sharecellar user add admin` (aucun mot de passe par défaut n'existe).

## Limites, sans fard

- Les raccourcis sont des fichiers `.url` vers un chemin UNC (`\\NAS\partage\…`) : ils fonctionnent **uniquement sur des postes Windows en réseau local ou VPN** — pas depuis le web, Teams, un Mac ou un mobile. Les droits d'accès sont ceux du NAS, pas de SharePoint.
- Les fichiers archivés sortent de la recherche SharePoint, de Copilot et de l'indexation du contenu.
- Non préservés : le *contenu* des anciennes versions (la liste des versions est consignée), les URL de liens de partage, commentaires, état de co-édition. Voir le champ `not_preserved` du sidecar.
- La date de création Windows ne peut pas être positionnée sous Linux ; elle est stockée dans le sidecar. La date de modification est préservée.
- Les fichiers sous politique/étiquette de rétention Purview ou conservation légale ne doivent pas être supprimés : les étiquettes sont lues via Graph quand c'est possible ; **les conservations légales ne sont pas visibles via Graph** — excluez ces sites/bibliothèques de la configuration.
- Une politique de rétention qui conserve le contenu supprimé (bibliothèque de conservation) peut laisser le quota occupé malgré la suppression. À vérifier sur votre tenant.
- La v0.1 traite les fichiers un par un (pas de transferts parallèles).

## Inconnues à lever

Vérifié seulement contre le double en mémoire, à confirmer sur un vrai tenant (suivi dans [docs/testing.md](docs/testing.md)) : synchronisation OneDrive et ouverture des raccourcis `.url` ; `permanentDelete` avec `Sites.Selected` ; lecture de `retentionLabel` avec `Sites.Selected` ; égalité du quickXorHash avec celui de SharePoint sur de vrais fichiers ; baisse réelle du quota.

## Développement

```bash
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
pytest && ruff check src tests
git config core.hooksPath .githooks     # contrôle des secrets avant chaque commit
```

Voir [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md).
