#!/bin/bash
# Sauvegarde de la base et des medias de Meet and Roll (fiche 0.6).
#
#   deploy/sauvegarde.sh [dossier]          # dossier par defaut : ./sauvegardes
#
# Variables facultatives :
#   COMPOSE_FILE        fichiers compose (en production : docker-compose.yml:docker-compose.prod.yml)
#   RETENTION_JOURS     duree de conservation des sauvegardes locales (defaut 14)
#   COPIE_DISTANTE      destination rsync hors du serveur (ex. sauvegarde@autre-serveur:meetnroll/)
#
# A planifier par le cron de l'hote, par exemple chaque nuit :
#   15 3 * * * cd /srv/meetnroll && COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml deploy/sauvegarde.sh /srv/sauvegardes/meetnroll
set -euo pipefail
cd "$(dirname "$0")/.."

DOSSIER="${1:-./sauvegardes}"
RETENTION_JOURS="${RETENTION_JOURS:-14}"
HORODATAGE="$(date +%Y-%m-%d_%H%M%S)"

set -a
# shellcheck disable=SC1091
. ./.env
set +a
DB_NAME="${DB_NAME:-meetnroll}"
DB_USER="${DB_USER:-meetnroll}"

mkdir -p "$DOSSIER"
BASE="$DOSSIER/meetnroll-db-$HORODATAGE.dump"
MEDIAS="$DOSSIER/meetnroll-media-$HORODATAGE.tar.gz"

echo "Base -> $BASE"
docker compose exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" --format=custom > "$BASE.partiel"
mv "$BASE.partiel" "$BASE"

echo "Medias -> $MEDIAS"
docker compose run --rm --no-deps -T django tar -C /app/media -czf - . > "$MEDIAS.partiel"
mv "$MEDIAS.partiel" "$MEDIAS"

# Rotation : uniquement les fichiers de sauvegarde de Meet and Roll, dans ce dossier.
find "$DOSSIER" -maxdepth 1 -type f \
    \( -name 'meetnroll-db-*.dump' -o -name 'meetnroll-media-*.tar.gz' \) \
    -mtime "+$RETENTION_JOURS" -print -delete

if [ -n "${COPIE_DISTANTE:-}" ]; then
    echo "Copie hors du serveur -> $COPIE_DISTANTE"
    rsync -a "$BASE" "$MEDIAS" "$COPIE_DISTANTE"
fi
echo "Sauvegarde terminee."
