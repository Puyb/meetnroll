#!/bin/bash
# Healthcheck du service django : interroge /api/v1/sante.
# L'en-tete Host doit figurer dans ALLOWED_HOSTS : premier element de ALLOWED_HOSTS,
# sinon SITE_DOMAIN, sinon le domaine par defaut.
set -euo pipefail
HOTE="${ALLOWED_HOSTS%%,*}"
HOTE="${HOTE:-${SITE_DOMAIN:-meet.enduroller.fr}}"
exec curl -fsS -H "Host: ${HOTE}" http://127.0.0.1:8000/api/v1/sante
