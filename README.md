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

Services lancés : `django` (site), `worker` (envoi des e-mails, canal Channels `mail`), `cron` (tâches planifiées de `deploy/crontab`), `db` (PostgreSQL) et `redis`. Le service `mail-in` (relève IMAP des réponses) ne démarre qu'avec `--profile mail-in`.

## Tests

```
scripts/test.sh                              # toute la suite, dans Docker, sur une vraie base PostgreSQL
scripts/test.sh comptes.tests.test_user      # un module, une classe ou une méthode
```

Le script échoue aussi si une migration manque.

## Configuration

Tout passe par `.env`, voir [`.env.example`](.env.example) : aucun secret n'est écrit dans `docker-compose.yml`. Le domaine public se règle avec `SITE_DOMAIN` (`meet.enduroller.fr` par défaut), dont dérivent `SITE_URL`, `ALLOWED_HOSTS`, `REPLY_DOMAIN` et `DEFAULT_FROM_EMAIL`. Mettre `HTTPS=True` en production : les cookies passent alors en `Secure`, avec le préfixe `__Host-`.
