#!/bin/bash
# Lance une commande dans frontend/ avec Node 20, dans un conteneur (Node n'est pas requis sur l'hote).
# Les fichiers crees appartiennent a l'utilisateur courant.
#
#   scripts/node.sh npm ci
#   scripts/node.sh npm run test
set -euo pipefail
cd "$(dirname "$0")/../frontend"
TTY=()
[ -t 0 ] && TTY=(-it)
exec docker run --rm "${TTY[@]}" -u "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$PWD/..:/depot" -w /depot/frontend node:20 "$@"
