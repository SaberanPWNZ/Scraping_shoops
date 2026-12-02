#!/bin/sh
set -eu
umask 077

BACKUP_DIR="${BACKUP_DIR:-/backups}"
BACKUP_HOUR="${BACKUP_HOUR:-3}"
BACKUP_KEEP_DAYS="${BACKUP_KEEP_DAYS:-14}"
BACKUP_CHECK_SECONDS="${BACKUP_CHECK_SECONDS:-60}"

log() {
    echo "$(date '+%F %T') backup: $*"
}

urlencode() {
    printf %s "$1" | od -An -tx1 | tr -d ' \n' | sed 's/../%&/g'
}

notify() {
    [ -n "${TELEGRAM_BOT_TOKEN:-}" ] || return 0
    text=$(urlencode "$1")
    for chat in $(echo "${TELEGRAM_ADMIN_IDS:-}" | tr -d '[] ' | tr ',' ' '); do
        wget -q -O /dev/null -T 20 \
            --post-data "chat_id=${chat}&text=${text}" \
            "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendMessage" \
            || log "telegram notification to ${chat} failed"
    done
}

dump() {
    kind="$1"
    mkdir -p "$BACKUP_DIR"
    target="${BACKUP_DIR}/${PGDATABASE}_${kind}_$(date +%F_%H%M).dump"
    if pg_dump -Fc -f "${target}.partial" && pg_restore --list "${target}.partial" >/dev/null; then
        mv "${target}.partial" "$target"
        log "created $(basename "$target") ($(du -h "$target" | cut -f1))"
    else
        rm -f "${target}.partial"
        log "FAILED for ${PGDATABASE}"
        notify "⚠️ Бекап бази ${PGDATABASE} не вдався ($(date '+%F %H:%M')). Перевірте контейнер db_backup."
        return 1
    fi
}

prune() {
    find "$BACKUP_DIR" -maxdepth 1 -name '*.dump' -mtime "+$((BACKUP_KEEP_DAYS - 1))" -print -delete \
        | while read -r removed; do log "removed $(basename "$removed")"; done
}

done_today() {
    ls "${BACKUP_DIR}/${PGDATABASE}_daily_$(date +%F)_"*.dump >/dev/null 2>&1
}

loop() {
    log "scheduled daily at ${BACKUP_HOUR}:00, keeping ${BACKUP_KEEP_DAYS} days in ${BACKUP_DIR}"
    while true; do
        if [ "$(date +%H | sed 's/^0//')" -eq "$BACKUP_HOUR" ] && ! done_today; then
            dump daily && prune || true
        fi
        sleep "$BACKUP_CHECK_SECONDS"
    done
}

restore() {
    file="${1:-}"
    [ -f "$file" ] || { log "no such dump: ${file}"; exit 1; }
    [ "${2:-}" = "--yes" ] || { log "restore replaces ${PGDATABASE}; rerun with --yes"; exit 1; }
    pg_restore --clean --if-exists --no-owner --single-transaction -d "$PGDATABASE" "$file"
    log "restored ${PGDATABASE} from $(basename "$file")"
}

case "${1:-}" in
    loop) loop ;;
    once) dump manual ;;
    prune) prune ;;
    list) ls -lh "$BACKUP_DIR" ;;
    restore) restore "${2:-}" "${3:-}" ;;
    *) echo "usage: $0 loop|once|prune|list|restore <file> --yes" >&2; exit 2 ;;
esac
