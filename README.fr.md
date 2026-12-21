<div align="center">

# ShareCellar

**SharePoint reste l'outil de travail. Ce que plus personne ne touche part dans la « cave » : le NAS que vous avez déjà payé.**

[![CI](https://github.com/nestyxx/sharecellar/actions/workflows/ci.yml/badge.svg)](https://github.com/nestyxx/sharecellar/actions/workflows/ci.yml)
[![Licence](https://img.shields.io/badge/licence-Apache--2.0-blue.svg)](LICENSE)
![Docker](https://img.shields.io/badge/docker-amd64%20%7C%20arm64-2496ED)
![État](https://img.shields.io/badge/état-pré--version%20v0.1-orange)

[English](README.md) · [Documentation](docs/) · [Sources du wiki](docs/wiki/) · [Journal des versions](CHANGELOG.md)

<img src="docs/img/ui-overview.jpg" alt="Interface web ShareCellar" width="720">

</div>

ShareCellar est un service Docker auto-hébergé. Il archive vers le NAS (Synology en priorité) les fichiers SharePoint
**non modifiés depuis N ans**, **vérifie chaque copie par hash**, supprime le fichier de SharePoint pour libérer du quota,
laisse un **raccourci** à sa place et tient un **journal d'audit permanent et infalsifiable**. Une **interface web
accessible uniquement en LAN** permet d'épingler des dossiers (« ne jamais archiver »), de définir une rétention par
dossier, de chercher dans l'archive, de restaurer et de relire tout l'historique.

> **État : v0.1, pré-version.** Moteur, CLI, interface web et 65 tests automatisés (dont la reprise après plantage)
> tournent contre un double Microsoft Graph en mémoire. La validation sur un vrai tenant est en cours, en lecture seule
> d'abord : voir [docs/testing.md](docs/testing.md) et [Inconnues](#inconnues-à-valider). **Démarrez toujours en `dry-run`.**

## Pourquoi

Les petites structures qui mettent tout dans SharePoint atteignent le quota du tenant (1 To + 10 Go par licence), et le
stockage supplémentaire se paie au Go et par mois, alors qu'elles possèdent déjà un NAS. ShareCellar utilise ce NAS comme
stockage froid pour les vieux fichiers, sans rclone ni service tiers : il parle directement à Microsoft Graph avec une
application Entra à moindre privilège (`Sites.Selected`).

## Fonctionnement

```
Bibliothèque SharePoint ──delta──▶ inventaire local (SQLite) ──ancienneté ≥ rétention──▶ candidats
   candidat :  téléchargement (par plages, reprenable) ─▶ vérif. taille + quickXorHash ─▶ dépôt atomique sur le NAS + JSON
               ─▶ suppression SharePoint (conditionnée à l'ETag) ─▶ raccourci « nom (archivé).url »
   à chaque étape : écrit en SQLite (reprise après plantage) + une ligne dans le journal permanent
```

## Sécurité, par couches

| Couche | Rôle |
|---|---|
| **Droit Entra en lecture seule** | Pour les tests, rôle `read` : Microsoft refuse lui-même toute écriture |
| **Mode** | `dry-run` (défaut) → `copy` (copie + vérification, SharePoint jamais écrit) → `live` |
| **Deux clés** | `live` exige aussi `safety.allow_deletions: true` ; le client HTTP rejette toute requête non-GET sinon |
| **Verrou de première suppression** | Suppressions bloquées tant qu'un `plan` relu n'est pas confirmé (`confirm-deletions`, ou l'interface avec mot de passe) |
| **Copie vérifiée** | Taille + quickXorHash identiques, sinon rien n'est supprimé |
| **Suppression conditionnelle** | `If-Match: <ETag>` : un fichier modifié entre-temps est épargné |
| **Limites** | `max_deletions_per_run`, disjoncteur sur le taux d'erreurs, fichier d'arrêt, bouton « arrêt d'urgence » |
| **Exclusions** | globs, fichiers extraits, chemins épinglés, étiquettes Purview (illisible ⇒ ignoré), raccourcis existants |
| **Journal** | `<archive>/_ShareCellar/journal/audit.log` (lisible) + `audit.jsonl` (chaîne SHA-256, `audit-verify`) ; jamais tourné, téléchargeable depuis l'interface |

## Essayer sans tenant

```bash
pip install .            # Python ≥ 3.11
sharecellar demo         # faux SharePoint + vrai moteur et vraie interface → http://127.0.0.1:8080
```

## Installation sur un NAS

1. Créer l'application Entra et lui donner l'accès **lecture** au site — [docs/entra-setup.md](docs/entra-setup.md) (script `scripts/New-ShareCellarApp.ps1`).
2. Déployer le conteneur — [docs/synology.md](docs/synology.md) (`docker-compose.example.yml`, `config.example.yaml`).
3. `sharecellar auth-check`, puis `sharecellar audit` (rapport en lecture seule : volume archivable par tranche d'âge).
4. `plan` → `run` en `dry-run` → `copy` → `live`, selon [docs/testing.md](docs/testing.md).
5. Créer un utilisateur web : `docker exec -it sharecellar sharecellar user add admin` (aucun mot de passe par défaut).
6. Mises à jour automatiques (optionnel) : [docs/updates.md](docs/updates.md).

## Travailler sur un fichier archivé

Le raccourci ouvre le fichier **sur le NAS**, où il peut être modifié. ShareCellar le détecte (taille et date, puis hash) et
l'affiche « Modifié sur le NAS ». Deux modes (`nas_edits.mode`) : **manuel** (bouton « Remonter la version du NAS »)
ou **automatique** (le fichier retourne dans SharePoint une fois laissé tranquille quelques minutes). Un dossier entier
peut aussi être remonté en un clic. Détails : [docs/nas-edits.md](docs/nas-edits.md) (en anglais).

## Commandes

`auth-check` · `sync` · `audit` · `plan` · `run [--mode]` · `confirm-deletions` · `revoke-deletions` · `restore <réf>` ·
`status` · `audit-verify` · `stop` / `resume` · `user` · `serve` · `demo` · `testdata`

## Limites, honnêtement

- Les raccourcis sont des fichiers `.url` vers un chemin UNC (`\\NAS\partage\…`) : ils fonctionnent **sur des postes Windows
  du réseau local ou du VPN uniquement**, pas depuis le web, Teams, un Mac ou un mobile. Les droits sont ceux du NAS, pas de SharePoint.
- Les fichiers archivés sortent de la recherche SharePoint et de Copilot.
- Non conservés : le *contenu* des anciennes versions (la liste est enregistrée), les liens de partage, les commentaires, la co-édition.
- La date de création Windows ne peut pas être posée depuis Linux (elle est dans le JSON) ; la date de modification est conservée.
- Fichiers sous politique ou étiquette de rétention Purview, ou conservation légale : ne pas supprimer. Les étiquettes se lisent
  via Graph quand c'est possible ; **les conservations légales sont invisibles pour Graph** : exclure ces sites.
- Une politique de rétention qui conserve les contenus supprimés peut laisser le quota occupé. À mesurer sur votre tenant.
- La v0.1 traite les fichiers un par un (pas de transferts parallèles).

## Inconnues à valider

Vérifié seulement contre le double en mémoire, à confirmer sur un vrai tenant ([docs/testing.md](docs/testing.md)) : synchronisation
et ouverture des raccourcis `.url` ; `permanentDelete` avec `Sites.Selected` ; lecture de `retentionLabel` avec `Sites.Selected` ;
égalité du quickXorHash avec celui de SharePoint ; baisse réelle du quota.

## Développement

```bash
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
pytest && ruff check src tests
git config core.hooksPath .githooks     # contrôle de secrets avant chaque commit
```

Voir [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md). Licence Apache-2.0.
