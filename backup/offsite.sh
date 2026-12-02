#!/bin/sh
set -eu
umask 077

BACKUP_DIR="${BACKUP_DIR:-/backups}"
REMOTE="${BACKUP_OFFSITE_REMOTE:-}"
KEEP_DAYS="${BACKUP_OFFSITE_KEEP_DAYS:-30}"
INTERVAL="${BACKUP_OFFSITE_INTERVAL_SECONDS:-900}"
STALE_HOURS="${BACKUP_OFFSITE_STALE_HOURS:-36}"
ALLOW_PLAIN="${BACKUP_OFFSITE_ALLOW_PLAIN:-false}"
STATE_DIR="${BACKUP_OFFSITE_STATE_DIR:-/tmp/offsite}"
LOG_TAG=offsite

. "$(dirname "$0")/common.sh"

remote_name() {
    echo "${REMOTE%%:*}"
}

remote_type() {
    rclone listremotes --long 2>/dev/null | awk -v name="$(remote_name):" '$1 == name { print $2 }'
}

require_remote() {
    [ -n "$REMOTE" ] || { log "BACKUP_OFFSITE_REMOTE is empty"; return 1; }
    case "$REMOTE" in *:*) ;; *) log "BACKUP_OFFSITE_REMOTE must look like <remote>:<path>"; return 1 ;; esac
    kind=$(remote_type) || return 1
    [ -n "$kind" ] || { log "remote '$(remote_name)' is not defined in $(rclone config file | tail -1)"; return 1; }
    if [ "$kind" != "crypt" ] && [ "$ALLOW_PLAIN" != "true" ]; then
        log "remote '$(remote_name)' is '${kind}', not 'crypt': refusing to upload unencrypted dumps"
        return 1
    fi
}

verify() {
    if [ "$(remote_type)" = "crypt" ]; then
        rclone cryptcheck "$BACKUP_DIR" "$REMOTE" --one-way --include '*.dump' --max-depth 1 --max-age "${KEEP_DAYS}d"
    else
        rclone check "$BACKUP_DIR" "$REMOTE" --one-way --include '*.dump' --max-depth 1 --max-age "${KEEP_DAYS}d"
    fi
}

upload() {
    require_remote || return 1
    # errexit is off inside functions called from `if`, so every step is checked explicitly.
    rclone copy "$BACKUP_DIR" "$REMOTE" --include '*.dump' --max-depth 1 --max-age "${KEEP_DAYS}d" --ignore-existing \
        || return 1
    verify || return 1
    rclone delete "$REMOTE" --include '*.dump' --max-depth 1 --min-age "${KEEP_DAYS}d" || return 1
    log "uploaded and verified dumps in ${REMOTE}"
}

newest_age_hours() {
    newest=$(rclone lsf "$REMOTE" --include '*.dump' --max-depth 1 --format t 2>/dev/null | sort | tail -1)
    [ -n "$newest" ] || { echo -1; return; }
    then=$(date -d "$(echo "$newest" | cut -c1-19 | tr 'T' ' ')" +%s 2>/dev/null) || { echo -1; return; }
    echo $(( ($(date +%s) - then) / 3600 ))
}

alert_once() {
    key="$1" message="$2"
    [ -f "${STATE_DIR}/${key}" ] && return 0
    touch "${STATE_DIR}/${key}"
    log "$message"
    notify "$message"
}

clear_alert() {
    key="$1" message="$2"
    [ -f "${STATE_DIR}/${key}" ] || return 0
    rm -f "${STATE_DIR}/${key}"
    log "$message"
    notify "$message"
}

tick() {
    if upload; then
        clear_alert failed "✅ Копіювання бекапів у ${REMOTE} знову працює."
    else
        alert_once failed "⚠️ Не вдалося скопіювати бекапи бази поза сервер (${REMOTE:-не налаштовано}). Перевірте контейнер db_backup_offsite."
        return 0
    fi
    age=$(newest_age_hours)
    if [ "$age" -lt 0 ] || [ "$age" -gt "$STALE_HOURS" ]; then
        alert_once stale "⚠️ Найновішому бекапу у зовнішньому сховищі більше ${STALE_HOURS} год. Перевірте db_backup."
    else
        clear_alert stale "✅ Свіжий бекап знову є у зовнішньому сховищі."
    fi
}

loop() {
    mkdir -p "$STATE_DIR"
    if [ -z "$REMOTE" ]; then
        log "disabled: set BACKUP_OFFSITE_REMOTE to copy dumps off the server"
        while true; do sleep 86400; done
    fi
    log "copying ${BACKUP_DIR} to ${REMOTE} every ${INTERVAL}s, keeping ${KEEP_DAYS} days"
    while true; do
        tick
        sleep "$INTERVAL"
    done
}

fetch() {
    name="$(basename "${1:-}")"
    [ -n "$name" ] || { log "usage: fetch <file name from 'list'>"; exit 2; }
    require_remote
    [ ! -e "${BACKUP_DIR}/${name}" ] || { log "${name} already exists in ${BACKUP_DIR}"; exit 1; }
    rclone copyto "${REMOTE%/}/${name}" "${BACKUP_DIR}/${name}.partial"
    mv "${BACKUP_DIR}/${name}.partial" "${BACKUP_DIR}/${name}"
    log "fetched ${name} into ${BACKUP_DIR}"
}

case "${1:-}" in
    loop) loop ;;
    sync) mkdir -p "$STATE_DIR"; upload ;;
    list) require_remote; rclone lsl "$REMOTE" --include '*.dump' --max-depth 1 | sort -k2,3 ;;
    fetch) fetch "${2:-}" ;;
    *) echo "usage: $0 loop|sync|list|fetch <file>" >&2; exit 2 ;;
esac
