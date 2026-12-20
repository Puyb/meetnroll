#!/bin/bash
# Tests de bout en bout (fiche 4.6) : base meetnroll_e2e, Mailpit, Playwright, dans Docker.
#
#   scripts/test-e2e.sh                       # toute la suite
#   scripts/test-e2e.sh -k parcours           # options de pytest
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || cp .env.example .env

arreter() { docker compose --profile e2e stop django-e2e mailpit >/dev/null 2>&1 || true; }
trap arreter EXIT

docker compose up -d db redis
until docker compose exec -T db sh -c 'pg_isready -h 127.0.0.1 -U "$POSTGRES_USER"' >/dev/null 2>&1; do
    sleep 1
done
# Base neuve a chaque passage (donnees relatives a la date du jour).
docker compose exec -T db sh -c 'dropdb -U "$POSTGRES_USER" --if-exists meetnroll_e2e && createdb -U "$POSTGRES_USER" meetnroll_e2e'
docker compose build django e2e
docker compose --profile e2e up -d --force-recreate mailpit django-e2e
echo -n "Attente du serveur e2e..."
until docker compose --profile e2e logs django-e2e 2>/dev/null | grep -q "serveur pret"; do
    echo -n "."
    sleep 2
done
sleep 3
echo " pret."
docker compose --profile e2e run --rm e2e pytest -v "$@"
