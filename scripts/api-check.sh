#!/bin/bash
# Regenere le schema OpenAPI et le client TypeScript, puis echoue s'ils different de la
# version committee (fiche 0.3). Appele par la CI (0.6).
#
#   scripts/api-check.sh                 # dans Docker (image du projet + node:20)
#   SANS_DOCKER=1 scripts/api-check.sh   # outils installes localement (CI)
#   scripts/api-check.sh --ecrire        # regenere sans verifier (apres une modification d'API)
set -euo pipefail
cd "$(dirname "$0")/.."

EXPORT=(./manage.py export_openapi_schema --api meetnroll.api.api --indent 2)
# Le schema contient le nom du cookie de session, qui depend de HTTPS : on fixe la valeur de
# production pour que l'export soit identique partout.

if [ -n "${SANS_DOCKER:-}" ]; then
    HTTPS=True "${EXPORT[@]}" > frontend/openapi.json
    (cd frontend && npm ci --no-audit --no-fund && npm run api:generate)
else
    [ -f .env ] || cp .env.example .env
    docker compose --profile test build test >&2
    docker compose --profile test run --rm -T --no-deps -e HTTPS=True test "${EXPORT[@]}" \
        > frontend/openapi.json
    scripts/node.sh sh -c "npm ci --no-audit --no-fund && npm run api:generate"
fi

if [ "${1:-}" = "--ecrire" ]; then
    exit 0
fi

if ! git diff --exit-code -- frontend/openapi.json frontend/src/api/schema.d.ts; then
    echo "Schema OpenAPI ou client TypeScript perime : lancer scripts/api-check.sh --ecrire" >&2
    exit 1
fi
echo "Schema OpenAPI et client TypeScript a jour."
