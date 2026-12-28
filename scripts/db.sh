#!/usr/bin/env bash
# Gestisce un PostgreSQL privato del progetto: niente sudo né servizi di sistema.
# Uso: scripts/db.sh start|stop|status
set -euo pipefail
cd "$(dirname "$0")/.."

data="$PWD/data/postgres"
port=5433  # diversa dalla 5432, per non toccare un eventuale PostgreSQL già installato

find_bin() {
    local dir
    for dir in "$(dirname "$(command -v initdb || echo /none/x)")" /usr/lib/postgresql/*/bin; do
        if [ -x "$dir/initdb" ]; then echo "$dir"; return; fi
    done
    echo "Manca PostgreSQL: installa il pacchetto postgresql-server" >&2
    exit 1
}
bin="$(find_bin)"

case "${1:-}" in
start)
    if [ ! -f "$data/PG_VERSION" ]; then
        mkdir -p "$data"
        "$bin/initdb" -D "$data" -U steamsearch --pwfile=<(echo steamsearch) \
            --auth=scram-sha-256 --encoding=UTF8 --locale=C.UTF-8 >/dev/null
    fi
    if ! "$bin/pg_ctl" -D "$data" status >/dev/null; then
        # Accetta solo connessioni da questo computer; nessun socket su disco.
        "$bin/pg_ctl" -D "$data" -l "$data/server.log" -w \
            -o "-p $port -c listen_addresses=127.0.0.1 -c unix_socket_directories=''" start >/dev/null
    fi
    export PGPASSWORD=steamsearch
    connect=(-h 127.0.0.1 -p "$port" -U steamsearch)
    if ! "$bin/psql" "${connect[@]}" -d steamsearch -c "" >/dev/null 2>&1; then
        "$bin/createdb" "${connect[@]}" steamsearch
    fi
    echo "PostgreSQL attivo sulla porta $port"
    ;;
stop) "$bin/pg_ctl" -D "$data" -m fast stop ;;
status) "$bin/pg_ctl" -D "$data" status ;;
*) echo "Uso: $0 start|stop|status" >&2; exit 2 ;;
esac
