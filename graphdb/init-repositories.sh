#!/bin/sh
set -eu

GRAPHDB_URL="${GRAPHDB_URL:-http://graphdb:7200}"

printf 'Waiting for GraphDB at %s...\n' "$GRAPHDB_URL"
until curl -fsS "$GRAPHDB_URL/rest/repositories" >/dev/null; do
    sleep 2
done

create_repository() {
    repository_id="$1"
    config_file="$2"

    if curl -fsS "$GRAPHDB_URL/rest/repositories/$repository_id" >/dev/null; then
        printf 'GraphDB repository %s already exists.\n' "$repository_id"
        return
    fi

    printf 'Creating GraphDB repository %s...\n' "$repository_id"
    curl -fsS -X POST \
        -H 'Accept: application/json' \
        -F "config=@$config_file" \
        "$GRAPHDB_URL/rest/repositories" >/dev/null
}

create_repository "workflows" "/config/repositories/workflows-config.ttl"
create_repository "data" "/config/repositories/data-config.ttl"

printf 'GraphDB repositories are ready.\n'
