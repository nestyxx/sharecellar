# Politique de sécurité

*English version: [SECURITY.md](SECURITY.md)*

## Signaler une vulnérabilité

**N'ouvrez pas de ticket public.** Utilisez le signalement privé de GitHub (onglet Security → *Report a vulnerability*) sur ce dépôt. Indiquez la version, une description et les étapes pour reproduire. Vous recevrez un accusé de réception sous quelques jours.

## Périmètre

Particulièrement intéressant : contournement de la lecture seule ou des verrous de suppression, suppression de données sans copie vérifiée, traversée de chemin dans l'archive ou le serveur de fichiers statiques, contournement de l'authentification ou de la limitation au LAN dans l'interface web, secrets apparaissant dans les journaux, falsification du journal que `audit-verify` ne détecte pas.

## Versions prises en charge

Avant la 1.0 : seule la dernière version reçoit des correctifs.

## Rappels pour les exploitants

Restez sur le réseau local, n'exposez jamais le port 8080 sur Internet, utilisez un certificat (pas un secret) pour Entra, accordez `Sites.Selected` sur le minimum de sites, sauvegardez l'archive du NAS et `data/`. Voir [docs/fr/security.md](docs/fr/security.md).
