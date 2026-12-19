#!/bin/bash
# Lance la suite de tests backend dans Docker, sur une vraie base PostgreSQL et Redis.
#
# Usage :
#   scripts/test.sh                              # toutes les apps
#   scripts/test.sh comptes.tests.test_user      # un module, une classe ou une methode
#
# PYTHONWARNINGS est transmis au conteneur, par exemple :
#   PYTHONWARNINGS=error::DeprecationWarning:comptes scripts/test.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
    echo ".env absent : copie de .env.example"
    cp .env.example .env
fi

docker compose --profile test up -d db redis
echo -n "Attente de PostgreSQL..."
until docker compose --profile test exec -T db \
        sh -c 'pg_isready -h 127.0.0.1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' >/dev/null 2>&1; do
    echo -n "."
    sleep 1
done
echo " pret."

WARN_ENV=()
if [ -n "${PYTHONWARNINGS:-}" ]; then
    WARN_ENV=(-e "PYTHONWARNINGS=$PYTHONWARNINGS")
fi

# Echoue si une migration manque
docker compose --profile test run --build --rm "${WARN_ENV[@]}" test ./manage.py makemigrations --check --dry-run
docker compose --profile test run --rm "${WARN_ENV[@]}" test ./manage.py test "$@"
