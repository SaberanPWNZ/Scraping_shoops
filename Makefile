DEV_COMPOSE = docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file .env.dev
PROD_ENV_FILE ?= .env.production
PROD_COMPOSE = APP_ENV_FILE=$(PROD_ENV_FILE) docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file $(PROD_ENV_FILE)

.PHONY: dev dev-build dev-down dev-logs dev-ps \
        prod prod-build prod-down prod-logs prod-ps \
        migrate migrate-create db-shell \
        prod-backup prod-backups prod-restore prod-backup-verify \
        prod-offsite-config prod-offsite-sync prod-offsite-list prod-offsite-fetch \
        api-types

dev:
	$(DEV_COMPOSE) up

dev-build:
	$(DEV_COMPOSE) up --build

dev-down:
	$(DEV_COMPOSE) down

dev-logs:
	$(DEV_COMPOSE) logs -f

dev-ps:
	$(DEV_COMPOSE) ps

prod:
	$(PROD_COMPOSE) up -d

prod-build:
	$(PROD_COMPOSE) up -d --build

prod-down:
	$(PROD_COMPOSE) down

prod-logs:
	$(PROD_COMPOSE) logs -f

prod-ps:
	$(PROD_COMPOSE) ps

migrate:
	$(DEV_COMPOSE) exec backend alembic upgrade head

migrate-create:
	$(DEV_COMPOSE) exec backend alembic revision --autogenerate -m "$(m)"

db-shell:
	$(DEV_COMPOSE) exec db psql -U postgres -d scraping_shops

prod-backup:
	$(PROD_COMPOSE) run --rm --no-deps db_backup sh /backup/backup.sh once

prod-backups:
	$(PROD_COMPOSE) run --rm --no-deps db_backup sh /backup/backup.sh list

prod-backup-verify:
	$(PROD_COMPOSE) run --rm --no-deps db_backup_verify sh /backup/verify.sh once

prod-restore:
	@test -n "$(FILE)" || (echo "usage: make prod-restore FILE=backups/<name>.dump" && exit 1)
	$(PROD_COMPOSE) stop backend celery_worker celery_beat
	$(PROD_COMPOSE) run --rm --no-deps db_backup sh /backup/backup.sh restore /backups/$(notdir $(FILE)) --yes
	$(PROD_COMPOSE) start backend celery_worker celery_beat

OFFSITE = $(PROD_COMPOSE) run --rm --no-deps db_backup_offsite

prod-offsite-config:
	$(PROD_COMPOSE) run --rm --no-deps --entrypoint rclone db_backup_offsite config

prod-offsite-sync:
	$(OFFSITE) sync

prod-offsite-list:
	$(OFFSITE) list

prod-offsite-fetch:
	@test -n "$(FILE)" || (echo "usage: make prod-offsite-fetch FILE=<name>.dump" && exit 1)
	$(OFFSITE) fetch $(notdir $(FILE))

OPENAPI_JSON ?= /tmp/pricepulse-openapi.json

api-types:
	cd backend && LOG_FILE=/tmp/pricepulse-openapi.log python -m scripts.export_openapi > $(OPENAPI_JSON)
	cd frontend && npx openapi-typescript $(OPENAPI_JSON) -o src/lib/api/schema.d.ts
