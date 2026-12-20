# Meet and Roll

Bourse aux équipiers des courses de roller en équipe. Le site met en relation des équipiers sans équipe et des équipes qui ont des places à pourvoir.

La conception se trouve dans [`docs/specification.md`](docs/specification.md) et les tâches dans [`docs/taches/`](docs/taches/README.md).

## Démarrage (Docker)

```
cp .env.example .env                                      # valeurs de développement
cp docker-compose.override.yml.dist docker-compose.override.yml   # monte le code (rechargement automatique)
docker compose up --build
docker compose exec django ./manage.py createsuperuser    # demande un e-mail, pas de nom d'utilisateur
```

Le site répond sur http://localhost:8000 et l'admin sur http://localhost:8000/admin/.

Données de démonstration (idempotent) : `docker compose exec django ./manage.py setup_donnees_demo` crée le compte `demo@example.com` et une course active et publiée, avec 7 catégories reprises d'un modèle d'enduroller.

Services lancés : `django` (site), `worker` (envoi des e-mails, canal Channels `mail`), `cron` (tâches planifiées de `deploy/crontab`), `db` (PostgreSQL) et `redis`. Le service `mail-in` (relève IMAP des réponses) ne démarre qu'avec `--profile mail-in`.

## Tests

```
scripts/test.sh                              # toute la suite, dans Docker, sur une vraie base PostgreSQL
scripts/test.sh comptes.tests.test_user      # un module, une classe ou une méthode
```

Le script échoue aussi si une migration manque.

Parcours de bout en bout (Playwright, Mailpit, base `meetnroll_e2e` recréée à chaque passage) : `scripts/test-e2e.sh` (options de pytest acceptées, par exemple `-k parcours`). Captures et traces des échecs dans `e2e/resultats/`.

## Frontend (Vue 3)

La SPA (`frontend/`) est servie par Django via django-vite. En développement, le service `vite` de l'override assure le rechargement à chaud (`VITE_DEV=True` dans `.env`). En production, l'image contient les fichiers construits. Node n'est pas nécessaire sur la machine : `scripts/node.sh` lance les commandes dans un conteneur Node 20.

```
scripts/node.sh npm ci
scripts/node.sh npm run test          # Vitest
scripts/node.sh npm run lint          # ESLint (aucune chaîne d'interface en dur : tout passe par vue-i18n)
scripts/node.sh npm run type-check
scripts/api-check.sh --ecrire         # après une modification d'API : schéma OpenAPI et client TypeScript
```

## Configuration

Tout passe par `.env`, voir [`.env.example`](.env.example) : aucun secret n'est écrit dans `docker-compose.yml`. Le domaine public se règle avec `SITE_DOMAIN` (`meet.enduroller.fr` par défaut), dont dérivent `SITE_URL`, `ALLOWED_HOSTS`, `REPLY_DOMAIN` et `DEFAULT_FROM_EMAIL`. Mettre `HTTPS=True` en production : les cookies passent alors en `Secure`, avec le préfixe `__Host-`.

## Déploiement

Production : `docker-compose.prod.yml`, documentation dans [`deploy/README.md`](deploy/README.md) (installation, reverse proxy, sauvegardes et restauration, déménagement).
