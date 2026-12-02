log() {
    echo "$(date '+%F %T') ${LOG_TAG:-backup}: $*"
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
