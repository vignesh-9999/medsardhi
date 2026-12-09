#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
pgroot="$PWD/.local-postgres"
pgbin="$pgroot/node_modules/@embedded-postgres/darwin-arm64/native/bin"
if [ ! -x "$pgbin/pg_ctl" ]; then
    echo "Install the local PostgreSQL binaries using the README instructions." >&2
    exit 1
fi
umask 077
mkdir -p "$pgroot/socket"
chmod 700 "$pgroot/socket"
if [ ! -f "$pgroot/data/PG_VERSION" ]; then
    "$pgbin/initdb" -D "$pgroot/data" -U medsaarthi -A trust --locale=C --encoding=UTF8
fi
if ! "$pgbin/pg_ctl" -D "$pgroot/data" status >/dev/null 2>&1; then
    "$pgbin/pg_ctl" -D "$pgroot/data" -l "$pgroot/server.log" -o "-h '' -k '$pgroot/socket'" start
fi
export SUPABASE_DATABASE_URL="postgresql://medsaarthi@/postgres?host=$pgroot/socket"
exec .venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 "$@"
