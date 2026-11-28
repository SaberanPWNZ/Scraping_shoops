# Правила для розробників

## Перевірки

Один лінтер на кожну частину. Ті самі перевірки запускають CI і `pre-commit`:

| | Команда |
|---|---|
| backend | `ruff check .` та `ruff format .` (налаштування в `backend/pyproject.toml`) |
| frontend | `npm run lint` (ESLint, `frontend/eslint.config.js`), `npm run check` (типи) |

## Стиль коду

- **Python:** PEP 8, snake_case для функцій і змінних. Тести мають назви в camelCase (`testSomethingHappens`): так склалося в проєкті, і лінтер це дозволяє.
- **Коментарі** пишемо лише там, де код сам себе не пояснює: обмеження зовнішньої системи, неочевидна причина. Коментар, що переказує код, не потрібен. Docstring-и не пишемо.
- **Налаштування.** Пороги, інтервали й ліміти виносимо в `core/config.py` і `.env`, а не пишемо в коді.
- **Шари:** див. [docs/architecture.md](docs/architecture.md). SQL пишемо лише в репозиторіях, бізнес-правила в сервісах, а роутери тільки приймають запит і повертають схему. Межі шарів перевіряє `tests/test_architecture.py`.
- **Схеми** лежать в `app/schemas/<ресурс>.py`. Перетворення з моделі робить classmethod схеми (`ItemListOut.from_item`).

## Тести

- `pytest` у `backend/` запускає unit-тести. Сервіси тестуються з фейковим Unit of Work і чергою з `tests/fakes.py`, без бази й Celery.
- `INTEGRATION_DB=1 pytest tests/integration` запускає тести на справжньому Postgres. У CI вони йдуть разом із перевіркою міграцій.
- Зміни в розборі сторінок магазинів супроводжуються зразком сторінки в `tests/fixtures/shops/`, див. [docs/adding-a-shop.md](docs/adding-a-shop.md).

## Міграції

```bash
alembic revision --autogenerate -m "short description"
alembic upgrade head && alembic check && alembic downgrade -1 && alembic upgrade head
```

Деплой застосовує міграцію до перезапуску сервісів, тому стара версія коду деякий час працює з новою схемою. Отже, міграція має бути сумісною зі старим кодом: спочатку додати колонку, а прибрати стару окремим наступним релізом.

## Коміти

Формат [Conventional Commits](https://www.conventionalcommits.org/): `feat(scraping): ...`, `fix(api): ...`, `refactor: ...`, `build: ...`, `ci: ...`. У тілі коміту пишемо, чому зроблено зміну, а не що змінено: що змінено, видно з diff.
