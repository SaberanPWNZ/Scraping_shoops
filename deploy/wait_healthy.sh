#!/bin/sh
set -u

TIMEOUT="${DEPLOY_HEALTH_TIMEOUT:-180}"
INTERVAL="${DEPLOY_HEALTH_INTERVAL:-5}"
HEALTHCHECKED="${DEPLOY_HEALTHCHECKED:-backend frontend}"
RUNNING="${DEPLOY_RUNNING:-celery_worker celery_beat nginx}"
MIN_UPTIME="${DEPLOY_MIN_UPTIME:-20}"
API_SERVICE="${DEPLOY_API_SERVICE:-backend}"
API_URL="${DEPLOY_API_URL:-http://localhost:8000/api/v1/health}"
# Celery is left out: its inspect() ping times out under load, and the worker container is checked above.
API_REQUIRED="${DEPLOY_API_REQUIRED:-database redis}"

container_state() {
    id=$(docker compose ps -q "$1" 2>/dev/null)
    [ -n "$id" ] || { echo missing; return; }
    docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$id"
}

uptime_seconds() {
    started=$(docker inspect -f '{{.State.StartedAt}}' "$(docker compose ps -q "$1")")
    echo $(( $(date +%s) - $(date -d "$started" +%s) ))
}

problems() {
    for svc in $HEALTHCHECKED; do
        state=$(container_state "$svc")
        [ "$state" = healthy ] || printf ' %s=%s' "$svc" "$state"
    done
    for svc in $RUNNING; do
        state=$(container_state "$svc")
        if [ "$state" != running ]; then
            printf ' %s=%s' "$svc" "$state"
        elif [ "$(uptime_seconds "$svc")" -lt "$MIN_UPTIME" ]; then
            printf ' %s=up<%ss' "$svc" "$MIN_UPTIME"
        fi
    done
}

api_health() {
    docker compose exec -T "$API_SERVICE" python -c "
import json, sys, urllib.request
body = json.load(urllib.request.urlopen('$API_URL', timeout=5))
failed = [k for k in '$API_REQUIRED'.split() if body.get(k) is not True]
print(' '.join(failed))
sys.exit(1 if failed else 0)
" 2>/dev/null
}

deadline=$(( $(date +%s) + TIMEOUT ))
while :; do
    bad=$(problems)
    if [ -z "$bad" ]; then
        failed=$(api_health) && { echo "All services healthy"; exit 0; }
        bad=" api:${failed:-unreachable}"
    fi
    if [ "$(date +%s)" -ge "$deadline" ]; then
        echo "Not healthy after ${TIMEOUT}s:$bad"
        exit 1
    fi
    sleep "$INTERVAL"
done
