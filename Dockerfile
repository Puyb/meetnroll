# Etage frontend : build Vite de la SPA (fichiers + manifeste dans /frontend_dist)
FROM node:20 AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12

ARG DEBUG=False
ARG SUPERCRONIC_VERSION=v0.2.52
ARG SUPERCRONIC_SHA256=e618162b8c48b42027460defcfebf68349011c99c65e263a9965623a035be48f

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DJANGO_SETTINGS_MODULE=meetnroll.settings \
    LOCAL_SETTINGS=.docker

RUN apt-get update && apt-get install -y --no-install-recommends libpq-dev gettext \
    && rm -rf /var/lib/apt/lists/*

# supercronic : execute deploy/crontab dans le service `cron`
RUN curl -fsSLo /usr/local/bin/supercronic \
        "https://github.com/aptible/supercronic/releases/download/${SUPERCRONIC_VERSION}/supercronic-linux-amd64" \
    && echo "${SUPERCRONIC_SHA256}  /usr/local/bin/supercronic" | sha256sum -c - \
    && chmod +x /usr/local/bin/supercronic

WORKDIR /app

COPY requirements.txt requirements_dev.txt /app/
RUN pip install --no-cache-dir -r requirements.txt \
    && if [ "$DEBUG" = "True" ]; then pip install --no-cache-dir -r requirements_dev.txt; fi

COPY . /app/
COPY --from=frontend /frontend_dist /app/frontend_dist
# Catalogues de traduction (fiche 8.2) recompiles a la construction (equivalent de
# compilemessages, sans charger les reglages)
RUN find /app -path "*/locale/*/LC_MESSAGES/django.po" -execdir msgfmt --check-format -o django.mo django.po \;

EXPOSE 8000

CMD ["./docker-start.sh"]
