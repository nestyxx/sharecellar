<div align="center">

# ShareCellar

**SharePoint reste l'outil de travail. Ce que plus personne ne touche part dans la « cave » : le NAS que vous avez déjà payé.**

[![CI](https://github.com/nestyxx/sharecellar/actions/workflows/ci.yml/badge.svg)](https://github.com/nestyxx/sharecellar/actions/workflows/ci.yml)
[![Licence](https://img.shields.io/badge/licence-Apache--2.0-blue.svg)](LICENSE)
![Docker](https://img.shields.io/badge/docker-amd64%20%7C%20arm64-2496ED)
![État](https://img.shields.io/badge/état-pré--version%20v0.5-orange)

[Documentation](docs/) · [Journal des versions](CHANGELOG.md) · [Sécurité](SECURITY.md) · [Contribuer](CONTRIBUTING.md)

<img src="docs/img/ui-overview.jpg" alt="Interface web ShareCellar" width="720">

</div>

ShareCellar est un service Docker auto-hébergé. Il archive vers le NAS (Synology en priorité) les fichiers SharePoint
**non modifiés depuis N ans**, **vérifie chaque copie par hash**, supprime le fichier de SharePoint pour libérer du quota,
laisse au choix un **raccourci** à sa place et tient un **journal d'audit permanent et infalsifiable**. Une **interface web
accessible uniquement en LAN** permet de cocher dans un explorateur les dossiers à archiver, de définir une rétention par
dossier, d'archiver **plusieurs sites SharePoint** (chacun avec sa rétention et son dossier sur le NAS), de chercher dans
l'archive, de restaurer et de relire tout l'historique. Sur le NAS, **chaque site a son dossier**, avec
son arborescence d'origine à l'intérieur, à côté d'un dossier `logs/` en texte brut que n'importe qui peut lire.

> **État : v0.8, pré-version.** Moteur, CLI, interface web et plus de 110 tests automatisés (dont la reprise après plantage)
> tournent contre un double Microsoft Graph en mémoire, et toute la chaîne (copie, vérification du hash, suppression, quota,
> restauration, travail sur le NAS) a été éprouvée sur le site de test d'un vrai tenant. La validation sur des données de
> production se poursuit, en lecture seule d'abord : voir [docs/testing.md](docs/testing.md) et
> [Inconnues](#inconnues-à-valider). **Démarrez toujours en `dry-run`.**

## Pourquoi

Les petites structures qui mettent tout dans SharePoint atteignent le quota du tenant (1 To + 10 Go par licence), et le
stockage supplémentaire se paie au Go et par mois, alors qu'elles possèdent déjà un NAS. ShareCellar utilise ce NAS comme
stockage froid pour les vieux fichiers, sans rclone ni service tiers : il parle directement à Microsoft Graph avec une
application Entra à moindre privilège (`Sites.Selected`).

## Fonctionnement

```
Bibliothèque SharePoint ──delta──▶ inventaire local (SQLite) ──ancienneté ≥ rétention──▶ candidats
   candidat :  téléchargement (par plages, reprenable) ─▶ vérif. taille + quickXorHash ─▶ dépôt atomique sur le NAS + JSON
               ─▶ suppression SharePoint (conditionnée à l'ETag) ─▶ raccourci « nom (archivé).url » (désactivable)
   à chaque étape : écrit en SQLite (reprise après plantage) + une ligne dans le journal permanent
```

Un passage qui échoue ou un certificat qui va expirer sont signalés dans l'interface et, si on l'active, par e-mail ou ntfy, avec un rapport quotidien ([les alertes](docs/user-guide.md#les-alertes)).

## Sécurité, par couches

| Couche | Rôle |
|---|---|
| **Droit Entra en lecture seule** | Pour les tests, rôle `read` : Microsoft refuse lui-même toute écriture |
| **Mode** | `dry-run` (défaut) → `copy` (copie + vérification, SharePoint jamais écrit) → `live` |
| **Deux clés** | `live` exige aussi `safety.allow_deletions: true` ; le client HTTP rejette toute requête non-GET sinon |
| **Verrou de première suppression** | Suppressions bloquées tant qu'un `plan` relu n'est pas confirmé (`confirm-deletions`, ou l'interface avec mot de passe). L'autorisation vaut bibliothèque par bibliothèque : un site ajouté ensuite ou une rétention raccourcie repassent par la relecture |
| **Copie vérifiée** | Taille + quickXorHash identiques, sinon rien n'est supprimé |
| **Suppression conditionnelle** | `If-Match: <ETag>` : un fichier modifié entre-temps est épargné |
| **Limites** | `max_deletions_per_run`, disjoncteur sur le taux d'erreurs, fichier d'arrêt, bouton « arrêt d'urgence » |
| **Exclusions** | globs, fichiers extraits, éléments décochés, étiquettes Purview (illisible ⇒ ignoré), raccourcis existants |
| **Journal** | `<archive>/logs/journal.log` (lisible, jour par jour) + `journal.jsonl` (chaîne SHA-256, `audit-verify`) ; jamais tourné, lisible et téléchargeable depuis l'interface |

## Ce que vous obtenez sur le NAS

```
\\NAS\archives\
├── Compta\                         un dossier par site : vos dossiers SharePoint, mêmes noms, même arborescence
├── logs\
│   ├── journal.log                 tout ce qui se passe, jour par jour, lisible par un humain
│   ├── runs.log                    une ligne par passage
│   └── runs\2026-12-21_0200_run-007.log
└── .sharecellar\                  interne (à masquer, voir docs/synology.md) : métadonnées de chaque fichier, téléchargements temporaires
```

Plusieurs sites ? Chacun a son dossier et sa rétention, à régler dans l'interface web (*Paramètres → Ajouter un site
SharePoint*) — voir [docs/layout-and-logs.md](docs/layout-and-logs.md).

## Essayer sans tenant

```bash
pip install .            # Python ≥ 3.11
sharecellar demo         # faux SharePoint + vrai moteur et vraie interface → http://127.0.0.1:8080
```

## Installation sur un NAS

1. Déployer le conteneur — [docs/synology.md](docs/synology.md) (`docker-compose.example.yml`, `config.example.yaml`).
2. Ouvrir `http://<nas>:8080`, créer le compte avec le jeton du journal et suivre l'assistant **Connexion** : certificat, application Entra avec accès **lecture** au site, test — [docs/entra-setup.md](docs/entra-setup.md) (script `scripts/New-ShareCellarApp.ps1`, ou tout dans `config.yaml`).
3. `sharecellar auth-check`, puis `sharecellar audit` (rapport en lecture seule : volume archivable par tranche d'âge).
4. `plan` → `run` en `dry-run` → `copy` → `live`, selon [docs/testing.md](docs/testing.md).
5. Créer un utilisateur web : `docker exec -it sharecellar sharecellar user add admin` (aucun mot de passe par défaut), puis
   ouvrir `http://<nas>:8080` : les sites, la rétention, la planification, le mode et le chemin réseau des raccourcis se règlent dans *Paramètres*.
6. Mises à jour automatiques (optionnel) : [docs/updates.md](docs/updates.md).

## Travailler sur un fichier archivé

Le raccourci ouvre le fichier **sur le NAS**, où il peut être modifié. ShareCellar le détecte (taille et date, puis hash) et
l'affiche « Modifié sur le NAS ». Deux modes (`nas_edits.mode`) : **manuel** (bouton « Remonter la version du NAS »)
ou **automatique** (le fichier retourne dans SharePoint une fois laissé tranquille quelques minutes). Un dossier entier
peut aussi être remonté en un clic. Détails : [docs/nas-edits.md](docs/nas-edits.md).

## Commandes

`auth-check` · `sync` · `audit` · `plan` · `run [--mode]` · `confirm-deletions` · `revoke-deletions` · `restore <réf>` ·
`status` · `audit-verify` · `stop` / `resume` · `user` · `identity show|reset` · `serve` · `demo` · `testdata`

## Documentation

| | |
|---|---|
| [Guide utilisateur](docs/user-guide.md) | l'interface web, page par page |
| [Arborescence, journaux et multi-sites](docs/layout-and-logs.md) | ce qui est écrit sur le NAS, lire les journaux, plusieurs sites |
| [Architecture et décisions](docs/architecture.md) | pile technique, machine à états, hypothèses Graph |
| [Application Entra](docs/entra-setup.md) | script ou portail, lecture seule d'abord |
| [Déploiement Synology](docs/synology.md) | dossiers, compose, SMB, retour arrière |
| [Mises à jour](docs/updates.md) | automatiques, version figée, retour arrière |
| [Travailler sur les fichiers archivés](docs/nas-edits.md) | modifier sur le NAS, remonter dans SharePoint, dossier entier |
| [Configuration](docs/configuration.md) | toutes les clés de `config.yaml` |
| [Modèle de sécurité](docs/security.md) | menaces, contrôles, risques résiduels |
| [Protocole de test](docs/testing.md) | lecture seule d'abord, phase par phase |
| [FAQ](docs/faq.md) | questions fréquentes |

## Limites, honnêtement

- Les raccourcis sont des fichiers `.url` vers un chemin UNC (`\\NAS\partage\…`) : ils fonctionnent **sur des postes Windows
  du réseau local ou du VPN uniquement**, pas depuis le web, Teams, un Mac ou un mobile. Les droits sont ceux du NAS, pas de SharePoint.
- Les fichiers archivés sortent de la recherche SharePoint et de Copilot.
- Non conservés : le *contenu* des anciennes versions (la liste est enregistrée), les liens de partage, les commentaires, la co-édition.
- La date de création Windows ne peut pas être posée depuis Linux (elle est dans le JSON) ; la date de modification est conservée.
- Fichiers sous politique ou étiquette de rétention Purview, ou conservation légale : ne pas supprimer. Les étiquettes se lisent
  via Graph quand c'est possible ; **les conservations légales sont invisibles pour Graph** : exclure ces sites.
- Une politique de rétention qui conserve les contenus supprimés peut laisser le quota occupé. À mesurer sur votre tenant.
- Les fichiers sont traités un par un (pas de transferts parallèles).

## Inconnues à valider

Confirmé sur le site de test d'un vrai tenant : le quickXorHash égale celui de SharePoint, `permanentDelete` fonctionne avec le
rôle `write` et le quota baisse aussitôt, les fichiers extraits sont détectés (avec un `$select` explicite), les raccourcis `.url`
se synchronisent par OneDrive et ouvrent le fichier du NAS dans Word, Excel et le lecteur PDF depuis un poste du réseau local.
Reste à confirmer ([docs/testing.md](docs/testing.md)) : lecture de `retentionLabel` avec `Sites.Selected` sur des fichiers étiquetés ; comportement avec une
politique de rétention qui conserve les contenus supprimés ; très grosses bibliothèques (centaines de milliers d'éléments).

## Développement

```bash
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
pytest && ruff check src tests
git config core.hooksPath .githooks     # contrôle de secrets avant chaque commit
```

Voir [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md). Licence Apache-2.0.
