# PricePulse

Стежить за цінами й наявністю товарів у партнерських інтернет-магазинах, порівнює їх із РРЦ і повідомляє в Telegram про зміни, демпінг і поломки парсингу.

| Частина | Стек |
|---|---|
| API | FastAPI, SQLAlchemy (async), Alembic, Pydantic v2 |
| Фонові задачі | Celery + Redis (worker і beat) |
| Скрапінг | httpx, curl_cffi, Playwright (chromium), Camoufox, Scrapling, ddddocr |
| Frontend | SvelteKit (Svelte 4), Tailwind, axios |
| Інфраструктура | Docker Compose, nginx, Prometheus, Grafana, GitHub Actions, GHCR |

## Швидкий старт (локально)

```bash
cp backend/.env.example .env.dev     # заповнити SECRET_KEY (≥ 32 символи) і паролі
make dev                             # усі сервіси з hot reload
make migrate                         # застосувати міграції
```

| Сервіс | Адреса |
|---|---|
| Frontend | http://localhost:3002 |
| API та Swagger | http://localhost:8002/docs |
| Flower (Celery) | http://localhost:5556 |
| Grafana | http://localhost:3001 |
| Postgres | localhost:5437 |

## Команди розробника

```bash
# backend
cd backend
pip install -r requirements-dev.txt
ruff check . && ruff format --check .     # єдиний лінтер і форматер
pytest                                     # unit-тести, тести архітектури і зразки сторінок магазинів
alembic revision --autogenerate -m "..."   # нова міграція

# frontend
cd frontend
npm ci
npm run lint      # ESLint, єдиний лінтер
npm run check     # перевірка типів svelte-check
npm run build
```

`pre-commit install` вмикає ті самі перевірки перед кожним комітом.

## Документація

- [docs/architecture.md](docs/architecture.md): шари, правила залежностей, як влаштовані скрапінг, сповіщення і фонові задачі.
- [docs/adding-a-shop.md](docs/adding-a-shop.md): як підключити новий магазин або полагодити розбір, коли магазин змінив верстку.
- [docs/backup.md](docs/backup.md): щоденний бекап бази, відновлення з дампа.

## Деплой

Пуш у `main` запускає CI: лінтери, тести, перевірку міграцій на Postgres і збирання образів. Образи backend, frontend і nginx публікуються в GHCR з тегом коміту. Після успішного CI workflow `Deploy to VPS`:

1. переходить на цей коміт;
2. завантажує готові образи (на сервері нічого не збирається);
3. застосовує міграції;
4. перезапускає сервіси з `docker-compose.yml` + `docker-compose.prod.yml`.
