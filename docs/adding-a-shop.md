# Як підключити магазин або полагодити розбір

## 0. Магазин і його домени

Магазин додається в інтерфейсі («+ Новий» у формі посилання або на сторінці партнерів), код для цього не потрібен. Посилання приймається, лише якщо його домен:

- є в списку доменів магазину (блок «Домени» на сторінці магазину), або
- містить назву чи slug магазину латиницею: `rozetka.com.ua` для Rozetka. Назва до 3 символів (`wo`) має збігатися з частиною домену повністю. Такий домен записується за магазином автоматично.

Посилання з домену іншого магазину відхиляється. Якщо домен не схожий на назву (`stls.store` для STYLUS, `allo.ua` для АЛЛО), додайте його в блоці «Домени». Правила: `app/domain/partner_domains.py`, перевірка: `app/services/partner_domain_service.py`.

## 1. Можливо, нічого писати не треба

Більшість магазинів віддають дані про товар у JSON-LD (`schema.org/Product`), і їх розбирає `GenericStrategy`: JSON-LD → CSS → meta. Додайте посилання в адмінці і подивіться результат. Окрема стратегія потрібна, лише якщо ціна або наявність виходять неправильними.

## 2. Збережіть сторінку як зразок

```bash
cd backend
python -m scripts.save_shop_fixture "https://shop.ua/product/123"
# магазин блокує сервер: збережіть сторінку з браузера (Ctrl+S) і передайте файлом
python -m scripts.save_shop_fixture --url "https://shop.ua/product/123" --html page.html
```

Скрипт створить `tests/fixtures/shops/<shop>/<name>.html` і `.json`. У `.json` записано те, що парсер розбирає зараз. **Звірте ці значення зі сторінкою в браузері і виправте вручну**:

```json
{
  "url": "https://shop.ua/product/123",
  "expected": { "price": 4599.0, "rrp_price": 5299.0, "availability": "in_stock", "title_contains": "Wacom" }
}
```

Збережіть принаймні дві сторінки: товар у наявності й товар, якого немає. Саме на сторінках «немає в наявності» розбір найчастіше бере ціну схожого товару.

`pytest tests/test_shop_fixtures.py` покаже, де розбір розходиться з очікуванням.

## 3. Напишіть стратегію

Файл `app/services/scraping/shops/<shop>.py`:

```python
from scrapling import Selector

from app.services.scraping.extraction.page import h1_text
from app.services.scraping.models import ScrapedProduct
from app.services.scraping.shops.base import DEFAULT_EXTRACTORS, HtmlShopStrategy


def extract_shop_sold(html: str) -> ScrapedProduct | None:
    page = Selector(html)
    if not page.css(".product-sold-out").first:
        return None  # не наш випадок: ланцюжок піде далі
    return ScrapedProduct(
        title=h1_text(page),
        price=None,
        availability="out_of_stock",
        raw_data={"source": "shop_sold"},
    )


class ExampleShopStrategy(HtmlShopStrategy):
    name = "shop"
    domains = ("shop.ua",)
    extractors = (extract_shop_sold, *DEFAULT_EXTRACTORS)
```

Що треба пам'ятати:

- **Розбирач** (extractor) — це чиста функція `html → ScrapedProduct | None`. `None` означає «не впізнав», і тоді спрацює наступний розбирач у ланцюжку.
- **`raw_data["source"]`** — коротка назва розбирача. Вона потрапляє в `last_extractor` посилання, і за нею щоденний звіт помічає зміну верстки.
- **`availability`** набуває одного зі значень `in_stock`, `out_of_stock`, `preorder`, `unknown`. Для schema.org-рядків використовуйте `normalize_availability()`, для цін `clean_price()` з `normalize.py`.
- **Сайт блокує звичайні запити:** поставте `impersonate = True` (curl_cffi видаватиме себе за Chrome) або перевизначте `fetch_html` і завантажуйте сторінку через `fetchers.browser`, як у `comfy.py`.
- **Магазин перенаправляє зі сторінки проданого товару:** успадкуйте `RedirectMeansSoldOutStrategy`, як `foxtrot.py`.

Зареєструйте стратегію в `shops/registry.py` (список `_STRATEGIES`).

## 4. Перевірте

```bash
pytest tests/test_shop_fixtures.py
ruff check . && ruff format .
```

## Коли магазин змінив верстку

Щоденний звіт «Стан парсингу магазинів» (о 08:30) показує магазини з ознаками поломки:

- статус наявності не розпізнано;
- сторінки раптом розбираються запасним CSS-парсером;
- однакова ціна в товарів із різною РРЦ;
- багато цін далеко від РРЦ.

Що робити:

1. Збережіть нову сторінку магазину як зразок (крок 2) і впишіть правильні значення.
2. `pytest tests/test_shop_fixtures.py` покаже, що саме розбирається неправильно.
3. Виправте розбирач магазину. Старі зразки мають і далі проходити.
