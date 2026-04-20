DEV_COMPOSE = docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file .env.dev
PROD_COMPOSE = docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env.production

.PHONY: dev dev-build dev-down dev-logs dev-ps \
        prod prod-build prod-down prod-logs prod-ps \
        migrate migrate-create db-shell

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
