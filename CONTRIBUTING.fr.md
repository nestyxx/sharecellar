# Contribuer

*English version: [CONTRIBUTING.md](CONTRIBUTING.md)*

Merci de votre aide. Le code, les commentaires, les messages de commit et la documentation technique sont en **anglais** ; la documentation destinée aux utilisateurs existe aussi en français ([docs/fr/](docs/fr/)).

## Mise en place

```bash
python -m venv .venv && . .venv/bin/activate     # Windows : .venv\Scripts\activate
pip install -e ".[dev]"
git config core.hooksPath .githooks              # contrôle de secrets à chaque commit
pytest && ruff check src tests && ruff format --check src tests
sharecellar demo                                  # lance l'interface contre un faux SharePoint
```

## Règles du jeu

- **La sécurité d'abord.** Tout ce qui écrit dans SharePoint doit passer par la garde de lecture seule de `GraphClient` et les verrous de `Archiver` (mode, `allow_deletions`, confirmation). Ajoutez un test qui prouve qu'un chemin d'échec ne supprime rien.
- **Aucun secret, identifiant de tenant, nom de client ni nom d'hôte réel** dans le code, les tests, la documentation, les journaux ou l'historique git. Utilisez `contoso` et des `0000…`. Le hook pre-commit et la CI le contrôlent.
- Le code du moteur reste idempotent et reprenable : écrire un changement d'état *avant* l'effet de bord suivant, avec un test de reprise après plantage (voir `tests/test_engine.py`, l'aide `Crash`).
- Le texte non fiable (noms de fichiers) dans l'interface passe par `textContent` ; pas d'`innerHTML`.
- L'API REST reste indépendante du moteur pour que l'interface soit remplaçable.
- Tout nouveau texte visible par l'utilisateur existe en français et en anglais.

## Pull requests

Des commits petits et ciblés, avec des messages clairs. Ajoutez des tests ; mettez à jour la documentation (EN et FR) et `CHANGELOG.md`. La CI doit être verte (tests en 3.11–3.13, lint, format, contrôle de secrets, construction de l'image multi-architecture).

## Tests sur un vrai tenant

Utilisez un site de test dédié et suivez [docs/fr/testing.md](docs/fr/testing.md). Ne pointez jamais l'outil sur un site de production pour reproduire un bug ; partagez plutôt les lignes du journal d'audit (elles ne contiennent aucun secret).
