#!/bin/sh
# Bootstrap or repair the ELEA authentication schema without removing any data.
set -eu

: "${ELEA_DB_USER:?Missing ELEA_DB_USER}"
: "${ELEA_DB_PASSWORD:?Missing ELEA_DB_PASSWORD}"
: "${ELEA_DB_NAME:?Missing ELEA_DB_NAME}"

schema_file="${ELEA_DB_SCHEMA_FILE:-/schema/init.sql}"

# Keep the password out of mysql CLI arguments and process command lines.
export MYSQL_PWD="$ELEA_DB_PASSWORD"

mysql --protocol=tcp --host=db --user="$ELEA_DB_USER" \
    --database="$ELEA_DB_NAME" < "$schema_file"

echo 'ELEA authentication schema is initialized (roles and users tables).'
