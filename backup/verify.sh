#!/bin/sh
set -eu
umask 077

BACKUP_DIR="${BACKUP_DIR:-/backups}"
VERIFY_WEEKDAY="${BACKUP_VERIFY_WEEKDAY:-7}"
VERIFY_HOUR="${BACKUP_VERIFY_HOUR:-5}"
VERIFY_TABLES="${BACKUP_VERIFY_TABLES:-alembic_version users_user items_item checker_partner}"
MAX_AGE_HOURS="${BACKUP_VERIFY_MAX_AGE_HOURS:-36}"
CHECK_SECONDS="${BACKUP_CHECK_SECONDS:-60}"
WORK_DIR="${BACKUP_VERIFY_WORK_DIR:-/var/lib/backup-verify}"
STATE_DIR="${BACKUP_VERIFY_STATE_DIR:-/tmp/backup-verify}"
LOG_TAG=verify

. "$(dirname "$0")/common.sh"

PGDATA="${WORK_DIR}/data"
SOCKET_DIR="${WORK_DIR}/run"

as_postgres() {
    su-exec postgres "$@"
}

newest_dump() {
    ls -t "$BACKUP_DIR"/*.dump 2>/dev/null | head -1
}

stop_server() {
    if [ -f "${PGDATA}/postmaster.pid" ]; then
        as_postgres pg_ctl -D "$PGDATA" -m immediate stop >/dev/null 2>&1 || true
    fi
    rm -rf "$PGDATA" "$SOCKET_DIR"
}

start_server() {
    stop_server
    mkdir -p "$PGDATA" "$SOCKET_DIR"
    chown postgres:postgres "$PGDATA" "$SOCKET_DIR"
    as_postgres initdb -D "$PGDATA" -U postgres --auth=trust --no-locale -E UTF8 >/dev/null 2>&1 || return 1
    as_postgres pg_ctl -D "$PGDATA" -w -l "${WORK_DIR}/server.log" \
        -o "-c listen_addresses='' -c unix_socket_directories=${SOCKET_DIR} -c fsync=off" \
        start >/dev/null || return 1
}

psql_local() {
    psql -h "$SOCKET_DIR" -U postgres -X -q -t -A -v ON_ERROR_STOP=1 "$@"
}

age_hours() {
    echo $(( ($(date +%s) - $(stat -c %Y "$1")) / 3600 ))
}

check_tables() {
    for table in $VERIFY_TABLES; do
        rows=$(psql_local -d verify -c "SELECT count(*) FROM \"${table}\"") || {
            echo "таблиці ${table} немає"
            return 1
        }
        [ "$rows" -gt 0 ] || { echo "таблиця ${table} порожня"; return 1; }
        printf '%s=%s ' "$table" "$rows"
    done
}

verify() {
    dump=$(newest_dump)
    [ -n "$dump" ] || { echo "у ${BACKUP_DIR} немає жодного бекапу"; return 1; }
    name=$(basename "$dump")
    age=$(age_hours "$dump")
    [ "$age" -le "$MAX_AGE_HOURS" ] || { echo "найновішому бекапу ${name} вже ${age} год"; return 1; }

    start_server || { echo "не вдалося запустити тимчасовий Postgres"; return 1; }
    psql_local -d postgres -c "CREATE DATABASE verify" >/dev/null || {
        echo "не вдалося створити тимчасову базу"
        return 1
    }
    if ! pg_restore -h "$SOCKET_DIR" -U postgres --no-owner --no-acl --exit-on-error \
        -d verify "$dump" 2>"${WORK_DIR}/restore.log"; then
        echo "${name} не відновлюється: $(tail -1 "${WORK_DIR}/restore.log")"
        return 1
    fi
    counts=$(check_tables) || { echo "${name}: ${counts}"; return 1; }
    echo "${name} відновлюється (${age} год тому): ${counts}"
}

run_once() {
    mkdir -p "$WORK_DIR"
    chown postgres:postgres "$WORK_DIR"
    if result=$(verify); then
        stop_server
        log "$result"
        return 0
    fi
    stop_server
    log "FAILED: ${result}"
    notify "⚠️ Перевірка бекапу не пройшла: ${result}. Перевірте db_backup."
    return 1
}

due() {
    [ "$(date +%u)" -eq "$VERIFY_WEEKDAY" ] \
        && [ "$(date +%H | sed 's/^0//')" -eq "$VERIFY_HOUR" ] \
        && [ ! -f "${STATE_DIR}/$(date +%G-W%V)" ]
}

loop() {
    mkdir -p "$STATE_DIR"
    log "restoring the newest dump every week on day ${VERIFY_WEEKDAY} at ${VERIFY_HOUR}:00"
    while true; do
        if due; then
            touch "${STATE_DIR}/$(date +%G-W%V)"
            run_once || true
        fi
        sleep "$CHECK_SECONDS"
    done
}

case "${1:-}" in
    loop) loop ;;
    once) run_once ;;
    *) echo "usage: $0 loop|once" >&2; exit 2 ;;
esac
