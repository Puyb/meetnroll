#!/bin/bash
# Demarrage du service `django` : migrations, fichiers statiques, puis serveur.
# Le worker mail a son propre service (`worker`), contrairement a enduroller.
set -e

./manage.py migrate --no-input
./manage.py collectstatic --no-input

if [ "$DEV_SERVER" = "True" ]; then
    echo "Serveur de developpement"
    exec ./manage.py runserver 0.0.0.0:8000
else
    echo "Serveur de production (uwsgi)"
    exec uwsgi --http-socket 0.0.0.0:8000 \
        --master \
        --enable-threads \
        --processes 4 \
        --buffer-size 32768 \
        --static-map /static=/app/_static \
        --static-map /media="${MEDIA_ROOT:-/app/media}" \
        --wsgi meetnroll.wsgi:application
fi
