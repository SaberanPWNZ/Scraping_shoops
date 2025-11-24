.PHONY: help build up down restart logs clean docker-check

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

docker-check: ## Check if Docker is running
	@docker info > /dev/null 2>&1 || (echo "❌ Docker is not running. Please start Docker Desktop and try again." && exit 1)
	@echo "✅ Docker is running"

docker-start: ## Start Docker Desktop (macOS)
	@echo "Starting Docker Desktop..."
	@open -a Docker
	@echo "Waiting for Docker to start..."
	@while ! docker info > /dev/null 2>&1; do sleep 2; done
	@echo "✅ Docker is now running"

build: docker-check ## Build containers
	docker-compose build --no-cache

up: docker-check ## Start all services
	docker-compose up -d

dev: docker-check ## Start development environment
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d

simple: docker-check ## Start simple environment (django + redis + nginx only)
	docker-compose -f docker-compose.simple.yml up --build -d

down: ## Stop all services
	docker-compose down

restart: ## Restart all services
	docker-compose restart

logs: ## View logs
	docker-compose logs -f

clean: ## Clean up containers and images
	docker-compose down -v --remove-orphans
	docker system prune -f

ssl: ## Generate SSL certificates
	mkdir -p nginx/ssl
	openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
		-keyout nginx/ssl/key.pem \
		-out nginx/ssl/cert.pem \
		-subj "/C=UA/ST=Ukraine/L=Kyiv/O=WACON/OU=IT/CN=localhost"

shell: ## Django shell
	docker-compose exec django python manage.py shell

migrate: ## Run migrations
	docker-compose exec django python manage.py migrate

collectstatic: ## Collect static files
	docker-compose exec django python manage.py collectstatic --noinput