#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
compose=(docker compose -f docker-compose.yml)

usage='Usage: bash start.sh [--local-catalog] [--auto-ports]'
local_catalog=false

for argument in "$@"; do
    case "$argument" in
        --local-catalog)
            local_catalog=true
            ;;
        --auto-ports)
            export HBNTORY_BACKOFFICE_PORT= HBNTORY_CLIENT_PORT= HBNTORY_MCP_PORT= HBNTORY_AI_PORT= HBNTORY_CATALOG_PORT=
            ;;
        --help|-h)
            printf '%s\n' "$usage"
            exit 0
            ;;
        *)
            printf '%s\n' "$usage" >&2
            exit 2
            ;;
    esac
done

if [[ "$local_catalog" == true ]]; then
    catalog_dir=${HBNTORY_CATALOG_DIR:-../hbntory-products-api}
    if [[ ! -f "$catalog_dir/Dockerfile" ]]; then
        printf 'Supplier Dockerfile not found in %s. Set HBNTORY_CATALOG_DIR to the supplier asset folder.\n' "$catalog_dir" >&2
        exit 1
    fi
    compose+=(-f docker-compose.catalog.yml)
fi

if ! docker compose version >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
    printf 'Start Docker and make sure Docker Compose is available, then rerun this script.\n' >&2
    exit 1
fi

umask 077
if [[ ! -f backoffice/.env ]]; then
    jwt_secret=$(od -An -N32 -tx1 /dev/urandom | tr -d '[:space:]')
    printf 'JWT_SECRET_KEY=%s\n' "$jwt_secret" > backoffice/.env
fi

if [[ ! -f product_mcp_server/.env ]]; then
    cp product_mcp_server/.env.example product_mcp_server/.env
fi

if [[ ! -f ai_service/.env ]]; then
    cp ai_service/.env.example ai_service/.env
    printf 'Set STRATA_BASE_URL and STRATA_API_KEY in ai_service/.env, then rerun this script.\n' >&2
    exit 1
fi

"${compose[@]}" up --build --detach --wait --wait-timeout 120
"${compose[@]}" exec -T backoffice sh -ec '
    if [ ! -f /app/data/.seeded ]; then
        python -m app.database.seed
        touch /app/data/.seeded
    fi
'

"${compose[@]}" exec -T ai_service python -c '
import os

missing = [key for key in ("STRATA_BASE_URL", "STRATA_API_KEY") if not os.getenv(key, "").strip()]
if missing:
    raise SystemExit("Set " + ", ".join(missing) + " in ai_service/.env and rerun the launcher.")
'

client_address=$("${compose[@]}" port client_web 80)
backoffice_address=$("${compose[@]}" port backoffice 8000)
ai_address=$("${compose[@]}" port ai_service 8003)
mcp_address=$("${compose[@]}" port product_mcp_server 8002)

printf '\nClient Web     http://localhost:%s/\n' "${client_address##*:}"
printf 'Backoffice     http://localhost:%s/backoffice/web/login/\n' "${backoffice_address##*:}"
printf 'API docs       http://localhost:%s/docs and http://localhost:%s/docs\n' "${backoffice_address##*:}" "${ai_address##*:}"
printf 'MCP            http://localhost:%s/mcp\n' "${mcp_address##*:}"

if [[ "$local_catalog" == true ]]; then
    catalog_address=$("${compose[@]}" port external-products-api 5000)
    printf 'Product API    http://localhost:%s/api/v1/products\n' "${catalog_address##*:}"
fi
