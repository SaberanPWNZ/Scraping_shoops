# Архітектура

## Шари backend

```
app/
  core/            конфіг, безпека (JWT, паролі), логування, БД, Redis, перевірка URL
  domain/          SQLAlchemy-моделі та чисті правила предметної області (link_health, AuditFilter)
  schemas/         Pydantic-схеми запитів і відповідей API
  infrastructure/  репозиторії, Unit of Work, зовнішні клієнти (Telegram-бот)
  services/        бізнес-логіка: товари, партнери, скрапінг, звіти, сповіщення
  tasks/           Celery: задачі, розклад beat, черга
  api/             FastAPI: роутери v1, залежності, middleware
  main.py          збирає застосунок
```

Шар може імпортувати лише шари під ним:

```
core  ←  domain  ←  schemas, infrastructure  ←  services  ←  tasks  ←  api
```

З `infrastructure` шар `api` бере тільки `unit_of_work`: роутери отримують готові сервіси з `api/deps.py`. Правила перевіряє `tests/test_architecture.py`. Імпорт не туди ламає CI.

## Запит до API

```
router (api/v1/*.py)
  → Depends(get_*_service)        api/deps.py створює сервіс із UnitOfWork
  → service                       перевіряє права й правила, кидає ServiceError
  → uow.<repository>              SQL живе тільки в репозиторіях
  → Schema.from_*(...)            схема будує відповідь з доменних об'єктів
```

- **Unit of Work** (`infrastructure/unit_of_work.py`) відкриває одну сесію на запит і дає доступ до всіх репозиторіїв (`uow.items`, `uow.links`, `uow.prices`…). Зміни фіксує лише `await uow.commit()` у сервісі.
- **Помилки.** Сервіси кидають `NotFoundError`, `ConflictError` та інші підкласи `ServiceError` з `services/errors.py`, а `api/error_handlers.py` перетворює їх на HTTP-відповіді. Сервіси нічого не знають про FastAPI.

## Скрапінг

```
services/scraping/
  scraper.py         ProductScraper: фасад, єдина точка входу
  models.py          ScrapedProduct, FailureKind, FetchFailure
  normalize.py       clean_price, normalize_availability
  fetching/          як отримати сторінку
    http.py            httpx з повторами
    impersonation.py   curl_cffi, що видає себе за Chrome
    browser.py         camoufox і chromium
    throttle.py        пауза між запитами до одного домену (Redis, із локальним запасним варіантом)
    failures.py        FailureLog: чому не вдалося (blocked / not_found / transient / parse / unsafe)
    fetchers.py        Fetchers: набір fetcher-ів, який отримує стратегія
  extraction/        як дістати товар із HTML; чисті функції html → ScrapedProduct | None
    jsonld.py  css.py  meta.py  canvas.py  page.py
  shops/             стратегії магазинів
    base.py            ShopStrategy, HtmlShopStrategy, RedirectMeansSoldOutStrategy
    registry.py        домен → стратегія
```

Як проходить один скрапінг:

1. `ProductScraper.scrape(url)` перевіряє, що URL публічний, і чекає своєї черги для домену.
2. `registry.get_strategy(url)` вибирає стратегію (Strategy) за доменом. Для невідомого домену береться `GenericStrategy`.
3. `HtmlShopStrategy` завантажує HTML і проганяє `extractors` по черзі (Chain of Responsibility): перший розбирач, що повернув товар, перемагає. Типовий ланцюжок: JSON-LD → CSS → meta. Магазин ставить свій розбирач першим, якщо його сторінка має особливості.
4. Якщо нічого не вийшло, причина лишається в `scraper.last_failure`. Блокування або 429 «штрафує» домен, і наступні запити до нього підуть рідше.

`LinkScrapeService` записує результат у базу:

- перевіряє ціну через `price_guard`: різкі стрибки відкидаються як підозрілі;
- нову наявність застосовує лише після `AVAILABILITY_CONFIRM_SCRAPES` однакових скрапінгів поспіль;
- зберігає, яким розбирачем і з яким статусом розібрано сторінку (`last_extractor`, `last_availability`).

`scrape_quality.py` за цими полями щодня шукає магазини, у яких, схоже, змінилась верстка.

Зразки збережених сторінок у `tests/fixtures/shops/` перевіряють, що розбір дає очікувану ціну. Див. [adding-a-shop.md](adding-a-shop.md).

## Сповіщення

Сервіси публікують події (`services/notifications/events.py`: `PriceChanged`, `AvailabilityChanged`, `RrpCrossed`, `LinkFailing`…) у шину `EventBus` (Observer). Підписники реєструються в `get_event_bus()`:

- `telegram.py`: таблиця `_ROUTES` визначає, яка подія з яким форматуванням іде в канал або адмінам;
- `webhooks.py`: шле зміни ціни й наявності на зовнішні webhook-и.

Помилка одного підписника не зупиняє інших. Нове сповіщення: додати подію, опублікувати її з сервісу і прописати маршрут в `_ROUTES`.

## Фонові задачі

- `tasks/celery_app.py`: налаштування Celery і розклад beat;
- `tasks/worker.py`: тонкі задачі, які лише викликають сервіси (`LinkScrapeService`, `RefreshAllService`, `ReportService`…) і вирішують, повторювати задачу чи здатись;
- `tasks/queue.py`: `CeleryScrapeQueue` надсилає задачі за іменем, тому сервіси й API не імпортують `worker`.

Розклад:

| Задача | Коли |
|---|---|
| `refresh_all_tracked_urls`: ставить у чергу всі активні посилання | щогодини, розподіляючи по годині |
| `scrape_item_link`: скрапінг одного посилання | з черги |
| `sync_catalog_sources`: імпорт товарів з активних джерел каталогу | кожні 10 хв |
| `send_shop_health_report`: стан парсингу магазинів | 08:30 |
| `send_dumping_report`: ціни нижче РРЦ | 09:00 |
| `purge_price_history`: видаляє історію цін, старшу за `PRICE_HISTORY_RETENTION_DAYS` | 03:30 |
| `compact_price_history`: прибирає повторні записи без змін (лишає зміни і один запис на добу) | вручну |

Сервіси ставлять задачі не напряму, а через інтерфейс `ScrapeQueue` (`services/scrape_queue.py`), тому в тестах замість Celery підставляється фейк. Масове оновлення (`services/refresh_service.py`) розподіляє посилання по годині так, щоб посилання одного магазину не йшли одне за одним.

## Каталог

Товари, РРЦ і оптові ціни імпортуються з джерел каталогу (таблиця `catalog_source`, сторінка «Каталог» для staff). Джерело — це вкладка Google-таблиці, бренд за замовчуванням і зіставлення колонок: поле товару → назва колонки або її буква (`#B`), якщо колонка без назви чи назва повторюється.

- `domain/catalog_import.py`: чисті правила. Пошук рядка заголовків, зіставлення за синонімами, розбір рядків, рядки-розділи (одна змістовна клітинка не в колонці назви) як категорія.
- `services/catalog_service.py`: перегляд без запису, імпорт, позначка «немає в прайсі».
- Імпорт спершу повністю розбирає таблицю. Якщо колонку перейменували, джерело отримує помилку, а в базу нічого не пишеться.
- Оновлюються лише поля, що змінились. Товари джерела, яких немає в таблиці, отримують `missing_from_source_at`. Якщо зникла більша частина (`CATALOG_MISSING_MAX_RATIO`), позначки не ставляться: це майже завжди помилка зіставлення.
- Джерело може бути файлом (`kind = "file"`): XLSX або CSV, які staff завантажує на сторінці «Каталог». Зіставлення колонок зберігається, сам файл — ні; новий прайс завантажується кнопкою на картці джерела, а автоімпорт кожні 10 хв такі джерела пропускає. Читання — `infrastructure/external/table_files.py` (кодування UTF-8 або Windows-1251, роздільник `;`, `,` чи табуляція; `.xls` не підтримується). Обмеження: `CATALOG_UPLOAD_MAX_MB`, `CATALOG_UPLOAD_MAX_UNPACKED_MB` (захист від zip-бомб), `CATALOG_UPLOAD_MAX_ROWS`; `defusedxml` захищає розбір XLSX. Якщо в новому XLSX один аркуш з іншою назвою, береться він.
- `GOOGLE_SHEET_*` в env потрібні лише для першого запуску: якщо джерел ще ніколи не було, вони створюються з цих змінних з тими самими здогадками, що й старий імпорт.

## Налаштування

Усі параметри задаються в `core/config.py` (pydantic-settings) і читаються з оточення або `.env`. Пороги, інтервали й ліміти змінюються там, а не в коді. Наприклад:

- `SCRAPE_DOMAIN_INTERVALS`, `SCRAPE_DOMAIN_MIN_INTERVAL`: як часто ходити на домен;
- `LINK_FAILURE_ALERT_THRESHOLD`, `LINK_STALE_HOURS`: коли посилання вважається проблемним;
- `AVAILABILITY_CONFIRM_SCRAPES`: скільки скрапінгів поспіль має підтвердити нову наявність;
- `PRICE_HISTORY_HEARTBEAT_HOURS`, `PRICE_HISTORY_RETENTION_DAYS`: історія цін пишеться при зміні ціни чи наявності і не рідше ніж раз на вказану кількість годин; старіші записи видаляються (0 вимикає очищення);
- `SCRAPE_QUALITY_*`: пороги щоденної перевірки якості розбору.

## Frontend

```
frontend/src/
  lib/api/         один модуль на ресурс API; client.ts: axios, токен, apiErrorMessage()
  lib/stores/      Svelte-стори зі станом, спільним для сторінок
  lib/components/  ui/ (Button, Card, Input, Pagination) і по теці на сторінку: item/, items/, partner/, tasks/, users/, dashboard/
  lib/items/       чисті функції списку товарів: фільтри, сортування, CSV
  lib/format.ts    формат дат і цін, «N хв тому», колір ціни відносно РРЦ
  lib/users.ts     ім'я та ініціал користувача
  lib/poller.ts    опитування сервера під час оновлення цін (старт, стоп, ліміт спроб)
  lib/download.ts  збереження файлу (CSV) з браузера
  routes/          сторінки SvelteKit: завантажують дані й складають компоненти
```

Сторінки звертаються до backend лише через `lib/api`. Текст помилки для користувача дає `apiErrorMessage(e, 'запасний текст')`. Логіка без розмітки живе в `lib/*.ts`, а не всередині `.svelte`. Компонент отримує дані через props, а про зміни повідомляє колбеками `onChanged`, `onError`.
