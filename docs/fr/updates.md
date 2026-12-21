# Mises à jour : automatiques, figées, retour arrière

*English version: [../updates.md](../updates.md)*

## Comment une version arrive sur le NAS

```
git tag vX.Y.Z  ──▶  GitHub Actions construit l'image (amd64 + arm64)  ──▶  ghcr.io/nestyxx/sharecellar:{X.Y.Z, X.Y, latest}
                                                                              │
                                  Watchtower (03:30, étiquette opt-in) récupère la nouvelle image et recrée le conteneur
                                  Diun (optionnel) envoie une notification quand une nouvelle étiquette apparaît
```

Rien ne change sur un NAS tant qu'une **étiquette de version** n'est pas publiée : un push sur `main` n'atteint jamais l'image `latest`. L'état persistant (SQLite) et le journal sont sur des
volumes : une mise à jour ne perd rien, et la « confirmation de première suppression » est stockée en base : une nouvelle version ne peut pas se mettre à supprimer toute seule.

## Activer les mises à jour automatiques

1. Dans votre projet compose ShareCellar, gardez l'étiquette `com.centurylinklabs.watchtower.enable: "true"` (présente dans `docker-compose.example.yml`).
2. Déployez `docker-compose.autoupdate.yml` comme projet à part (Container Manager / Dockge) : Watchtower ne touche que les conteneurs portant cette étiquette, une fois par nuit (03:30 par défaut).
3. Vérifiez : `docker logs watchtower` et l'événement de journal `service_started` (il enregistre la version).

Note de sécurité : Watchtower monte le socket Docker, équivalent root sur l'hôte. Il est figé sur une version, tourne en lecture seule avec toutes les capacités retirées, sans port publié. Ne l'exposez pas.

## Figer une version (recommandé en production)

Utilisez une étiquette de version au lieu de `latest` et mettez-la à jour à la main pendant votre fenêtre de maintenance :

```yaml
image: ghcr.io/nestyxx/sharecellar:0.2        # suit uniquement la série 0.2.x
```

Watchtower met encore à jour dans cette étiquette (un nouveau `0.2.x`), jamais d'une version mineure à l'autre.

## Pousser un correctif vite (« quelque chose a cassé »)

```bash
git tag v0.2.1 && git push origin v0.2.1      # la CI construit et publie l'image
```

Chaque NAS portant l'étiquette opt-in la récupère à 03:30, ou tout de suite :

```bash
docker compose pull && docker compose up -d                       # sur le NAS
docker exec watchtower /watchtower --run-once --label-enable      # ou forcer Watchtower maintenant
```

## Revenir en arrière

```bash
# dans le fichier compose, figez l'étiquette précédente qui fonctionnait, puis :
docker compose up -d
```

Si vous utilisez Watchtower, figez l'étiquette (`:0.1.5`) pour qu'il ne remonte pas à `latest`.

## Ce que montre le journal

Chaque démarrage écrit `event:service_started` avec la version, le mode et l'état des suppressions : une mise à jour (ou un redémarrage inattendu) est toujours visible dans l'historique.
