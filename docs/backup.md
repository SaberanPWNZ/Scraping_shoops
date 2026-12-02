# Бекап і відновлення бази

## Як працює

Сервіс `db_backup` з `docker-compose.prod.yml` раз на добу робить дамп Postgres (`pg_dump -Fc`, стиснений формат) і кладе його на диск сервера.

- Дамп спочатку пишеться у файл `.partial`. Готовим він стає лише після того, як `pg_restore --list` прочитав його без помилок. Тому половинчастий дамп ніколи не виглядає справжнім.
- Файли називаються `<база>_daily_<дата>_<час>.dump` (за розкладом) або `<база>_manual_...` (вручну). Права на файл — `600`, бо в дампі є хеші паролів користувачів.
- Дампи, старші за `BACKUP_KEEP_DAYS`, видаляються після кожного щоденного бекапу.
- Якщо дамп не вдався, адміни з `TELEGRAM_ADMIN_IDS` отримують повідомлення в Telegram.

Скрипт: [backup/backup.sh](../backup/backup.sh). Він запускається на тому самому образі `postgres:15-alpine`, що й база, тож версії `pg_dump` і сервера збігаються.

## Налаштування

| Змінна | За замовчуванням | Що задає |
|---|---|---|
| `BACKUP_DIR` | `./backups` | тека на сервері (відносно каталогу проєкту) |
| `BACKUP_HOUR` | `3` | година щоденного бекапу |
| `BACKUP_TZ` | `Europe/Kyiv` | часовий пояс для години і назв файлів |
| `BACKUP_KEEP_DAYS` | `14` | скільки днів зберігати дампи |

Бекап о 03:00 іде перед очищенням старої історії цін о 03:30.

## Команди

На сервері проєкт запускається з файлом `.env`, тому до `make` додається `PROD_ENV_FILE=.env`:

```sh
make prod-backup PROD_ENV_FILE=.env
make prod-backups PROD_ENV_FILE=.env
make prod-restore PROD_ENV_FILE=.env FILE=backups/scraping_shops_daily_2026-12-02_0300.dump
```

Без `make` (з каталогу проєкту, де заданий `COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml`):

```sh
docker compose run --rm --no-deps db_backup sh /backup/backup.sh once
docker compose run --rm --no-deps db_backup sh /backup/backup.sh list
```

## Відновлення

`make prod-restore`:

1. зупиняє `backend`, `celery_worker` і `celery_beat`, щоб ніхто не писав у базу;
2. відновлює базу з дампа (`pg_restore --clean --if-exists --single-transaction`): або все повністю, або нічого;
3. запускає сервіси знову.

Відновлення замінює поточні дані. Перед ним варто зробити свіжий `make prod-backup`, щоб можна було повернутися назад.

## Обмеження

Дампи лежать на тому самому сервері, що й база. Від помилки в даних чи невдалої міграції вони рятують, від втрати сервера — ні. Наступний крок — копіювати теку `backups/` поза сервер (S3/Backblaze B2 або інший хост через rsync).
