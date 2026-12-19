#!/bin/bash
# Restauration de la base et des medias a partir d'une sauvegarde (fiche 0.6).
# ATTENTION : remplace le contenu actuel de la base et des medias.
#
#   deploy/restauration.sh <fichier.dump> <fichier-media.tar.gz> [--oui]
#
# Sur une machine vierge : cloner le depot, creer .env, lancer `docker compose up -d db redis`,
# puis ce script. Les migrations eventuellement plus recentes sont jouees au demarrage.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ $# -lt 2 ]; then
    echo "Usage : $0 <fichier.dump> <fichier-media.tar.gz> [--oui]" >&2
    exit 2
fi
DUMP="$(realpath "$1")"
MEDIAS="$(realpath "$2")"
[ -f "$DUMP" ] && [ -f "$MEDIAS" ] || { echo "Fichier introuvable." >&2; exit 2; }

set -a
# shellcheck disable=SC1091
. ./.env
set +a
DB_NAME="${DB_NAME:-meetnroll}"
DB_USER="${DB_USER:-meetnroll}"

if [ "${3:-}" != "--oui" ]; then
    read -r -p "La base '$DB_NAME' et les medias vont etre remplaces. Continuer ? [o/N] " reponse
    [ "$reponse" = "o" ] || { echo "Abandon."; exit 1; }
fi

echo "Arret des services applicatifs"
docker compose stop django worker cron mail-in 2>/dev/null || true
docker compose up -d db redis
# En TCP : sur un volume neuf, le serveur temporaire d'initialisation n'ecoute que sur le socket.
until docker compose exec -T db pg_isready -h 127.0.0.1 -U "$DB_USER" -d "$DB_NAME" >/dev/null 2>&1; do
    sleep 1
done

echo "Restauration de la base"
docker compose exec -T db pg_restore -U "$DB_USER" -d "$DB_NAME" \
    --clean --if-exists --no-owner --no-privileges < "$DUMP"

echo "Restauration des medias"
docker compose run --rm --no-deps -T django \
    sh -c 'find /app/media -mindepth 1 -delete && tar -C /app/media -xzf -' < "$MEDIAS"

echo "Redemarrage"
docker compose up -d
echo "Restauration terminee."
