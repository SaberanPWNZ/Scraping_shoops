# Scraping Shops - FastAPI + SvelteKit

Modern web application for tracking and comparing prices across Ukrainian e-commerce stores.

## Tech Stack

### Backend
- **Framework**: FastAPI 0.109+
- **Database**: PostgreSQL 15+ with asyncpg
- **ORM**: SQLAlchemy 2.0 (async)
- **Migrations**: Alembic
- **Authentication**: JWT with python-jose
- **Background Tasks**: Celery + Redis
- **Scraping**: BeautifulSoup4, Playwright, httpx
- **Telegram**: aiogram 3.x

### Frontend
- **Framework**: SvelteKit 2.0
- **Language**: TypeScript
- **Styling**: Tailwind CSS 3.x
- **HTTP Client**: Fetch API
- **State Management**: Svelte Stores

## Project Structure

```
├── backend/
│   ├── app/
│   │   ├── core/              # Configuration, database, security
│   │   ├── domain/            # Models and schemas
│   │   ├── infrastructure/    # Repositories and external services
│   │   ├── services/          # Business logic
│   │   ├── api/               # REST API endpoints
│   │   └── tasks/             # Background tasks
│   ├── alembic/               # Database migrations
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── lib/
│   │   │   ├── components/    # Reusable components
│   │   │   ├── stores/        # Svelte stores
│   │   │   ├── api/           # API client
│   │   │   └── utils/         # Utilities
│   │   └── routes/            # Pages
│   ├── package.json
│   └── Dockerfile
└── docker-compose.new.yml
```

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Node.js 20+ (for local frontend development)
- Python 3.11+ (for local backend development)

### Using Docker (Recommended)

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd Scraping_shoops
   ```

2. **Create environment file**
   ```bash
   cp backend/.env.example backend/.env
   # Edit backend/.env and set your values
   ```

3. **Start services**
   ```bash
   docker-compose -f docker-compose.new.yml up -d
   ```

4. **Run migrations**
   ```bash
   docker-compose -f docker-compose.new.yml exec backend alembic upgrade head
   ```

5. **Create superuser** (optional)
   ```bash
   docker-compose -f docker-compose.new.yml exec backend python -m app.scripts.create_superuser
   ```

6. **Access the application**
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - API Docs: http://localhost:8000/docs

### Local Development

#### Backend

1. **Create virtual environment**
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment**
   ```bash
   cp .env.example .env
   # Edit .env with your local settings
   ```

4. **Run migrations**
   ```bash
   alembic upgrade head
   ```

5. **Start development server**
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

#### Frontend

1. **Install dependencies**
   ```bash
   cd frontend
   npm install
   ```

2. **Start development server**
   ```bash
   npm run dev
   ```

3. **Access at** http://localhost:5173

## API Documentation

Once the backend is running, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Architecture

### SOLID Principles

- **Single Responsibility**: Each class has one clear purpose
- **Open/Closed**: Extensible through inheritance (e.g., scrapers)
- **Liskov Substitution**: All scrapers are interchangeable
- **Interface Segregation**: Small, focused interfaces
- **Dependency Inversion**: Depend on abstractions (repositories, services)

### Backend Layers

1. **API Layer** (`app/api/`)
   - REST endpoints
   - Request/response handling
   - Authentication/authorization

2. **Service Layer** (`app/services/`)
   - Business logic
   - Data transformation
   - External service integration

3. **Infrastructure Layer** (`app/infrastructure/`)
   - Repository pattern for data access
   - External service wrappers (Telegram, etc.)

4. **Domain Layer** (`app/domain/`)
   - SQLAlchemy models
   - Pydantic schemas

### Scraping Architecture

- **Base Scraper**: Abstract class defining scraper interface
- **Scraper Factory**: Creates scrapers for specific stores
- **Partner Detector**: Identifies store from URL
- **Product Matcher**: Matches scraped products to catalog

## Database Migrations

### Create a new migration
```bash
cd backend
alembic revision --autogenerate -m "Description of changes"
```

### Apply migrations
```bash
alembic upgrade head
```

### Rollback last migration
```bash
alembic downgrade -1
```

## Testing

### Backend Tests
```bash
cd backend
pytest
```

### Frontend Tests
```bash
cd frontend
npm run test
```

## Deployment

### Production Build

1. **Build Docker images**
   ```bash
   docker-compose -f docker-compose.new.yml build
   ```

2. **Set production environment variables**
   ```bash
   export DEBUG=False
   export SECRET_KEY=<your-secret-key>
   # Set other production variables
   ```

3. **Start services**
   ```bash
   docker-compose -f docker-compose.new.yml up -d
   ```

## Environment Variables

### Backend

| Variable | Description | Default |
|----------|-------------|---------|
| `DEBUG` | Debug mode | `False` |
| `SECRET_KEY` | JWT secret key | **Required** |
| `POSTGRES_SERVER` | PostgreSQL host | `localhost` |
| `POSTGRES_USER` | PostgreSQL user | `postgres` |
| `POSTGRES_PASSWORD` | PostgreSQL password | **Required** |
| `POSTGRES_DB` | Database name | `scraping_shops` |
| `REDIS_HOST` | Redis host | `localhost` |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token | Optional |

### Frontend

| Variable | Description | Default |
|----------|-------------|---------|
| `VITE_API_URL` | Backend API URL | `http://localhost:8000/api/v1` |

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests
5. Submit a pull request

## License

MIT License

## Support

For issues and questions, please open a GitHub issue.
