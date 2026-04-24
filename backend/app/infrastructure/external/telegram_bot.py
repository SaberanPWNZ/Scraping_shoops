import asyncio
import io
import logging
from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, Message

from app.core.config import settings

logger = logging.getLogger(__name__)

router = Router()


def _is_admin(user_id: int) -> bool:
    return user_id in settings.telegram_admin_ids_list


@router.message(Command("demping"))
async def cmd_demping(message: Message) -> None:
    if not message.from_user or not _is_admin(message.from_user.id):
        return

    await message.answer("⏳ Збираю звіт...")

    try:
        file = await _build_excel()
    except Exception as exc:
        logger.error("demping report failed: %s", exc)
        await message.answer(f"❌ Помилка: {exc}")
        return

    await message.answer_document(
        document=BufferedInputFile(file.getvalue(), filename="demping_report.xlsx"),
        caption="📊 Звіт: демпінг та некоректна наявність",
    )


async def _build_excel() -> io.BytesIO:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from sqlalchemy import select, and_

    from app.core.database import AsyncSessionLocal
    from app.domain.models.item import Item, ItemPrice
    from app.domain.models.partner import Partner

    async with AsyncSessionLocal() as db:
        dumping_result = await db.execute(
            select(Item.article, Item.name, Item.rrp_price, ItemPrice.price, Partner.name)
            .join(ItemPrice, ItemPrice.item_id == Item.id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(
                and_(
                    Item.rrp_price.isnot(None),
                    ItemPrice.price < Item.rrp_price,
                    ItemPrice.is_available.is_(True),
                )
            )
            .order_by(Partner.name, Item.article)
        )
        dumping_rows = dumping_result.all()

        above_result = await db.execute(
            select(Item.article, Item.name, Item.rrp_price, ItemPrice.price, Partner.name)
            .join(ItemPrice, ItemPrice.item_id == Item.id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(
                and_(
                    Item.rrp_price.isnot(None),
                    ItemPrice.price > Item.rrp_price,
                    ItemPrice.is_available.is_(True),
                )
            )
            .order_by(Partner.name, Item.article)
        )
        above_rows = above_result.all()

        avail_result = await db.execute(
            select(Item.article, Item.name, Item.status, Partner.name)
            .join(ItemPrice, ItemPrice.item_id == Item.id)
            .join(Partner, Partner.id == ItemPrice.partner_id)
            .where(
                and_(
                    ItemPrice.is_available.is_(True),
                    Item.status.notin_(["у наявності"]),
                    Item.status.isnot(None),
                )
            )
            .order_by(Partner.name, Item.article)
        )
        avail_rows = avail_result.all()

    wb = openpyxl.Workbook()

    header_font = Font(bold=True, color="FFFFFF")
    header_fill_red = PatternFill(fill_type="solid", fgColor="C0392B")
    header_fill_yellow = PatternFill(fill_type="solid", fgColor="D4AC0D")
    header_fill_orange = PatternFill(fill_type="solid", fgColor="E67E22")
    center = Alignment(horizontal="center")

    ws_dump = wb.active
    ws_dump.title = "Демпінг"
    _write_sheet(
        ws_dump,
        headers=["Партнер", "Артикул", "Назва", "Ціна партнера", "РРЦ", "Різниця"],
        rows=[
            (partner, art, name, float(price), float(rrp), float(price) - float(rrp))
            for art, name, rrp, price, partner in dumping_rows
        ],
        header_font=header_font,
        header_fill=header_fill_red,
        center=center,
        col_widths=[20, 15, 40, 16, 12, 12],
    )

    ws_above = wb.create_sheet("Вище РРЦ")
    _write_sheet(
        ws_above,
        headers=["Партнер", "Артикул", "Назва", "Ціна партнера", "РРЦ", "Різниця"],
        rows=[
            (partner, art, name, float(price), float(rrp), float(price) - float(rrp))
            for art, name, rrp, price, partner in above_rows
        ],
        header_font=header_font,
        header_fill=header_fill_yellow,
        center=center,
        col_widths=[20, 15, 40, 16, 12, 12],
    )

    ws_avail = wb.create_sheet("Некоректна наявність")
    _write_sheet(
        ws_avail,
        headers=["Партнер", "Артикул", "Назва", "Статус товару"],
        rows=[(partner, art, name, status) for art, name, status, partner in avail_rows],
        header_font=header_font,
        header_fill=header_fill_orange,
        center=center,
        col_widths=[20, 15, 40, 20],
    )

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def _write_sheet(ws, headers, rows, header_font, header_fill, center, col_widths):
    ws.append(headers)
    for col_idx, cell in enumerate(ws[1], start=1):
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center
        ws.column_dimensions[cell.column_letter].width = col_widths[col_idx - 1]
    for row in rows:
        ws.append(list(row))


async def start_bot() -> None:
    if not settings.TELEGRAM_BOT_TOKEN:
        logger.warning("TELEGRAM_BOT_TOKEN not set, bot disabled")
        return

    from app.core.redis import get_redis

    redis = get_redis()
    while True:
        acquired = redis.set("bot:polling:lock", "1", nx=True, ex=60)
        if acquired:
            break
        logger.info("Telegram bot polling already running in another worker, retrying in 65s")
        await asyncio.sleep(65)

    async def _keep_lock():
        while True:
            await asyncio.sleep(30)
            redis.expire("bot:polling:lock", 60)

    lock_task = asyncio.create_task(_keep_lock())
    try:
        bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)
        dp = Dispatcher()
        dp.include_router(router)
        logger.info("Starting Telegram bot polling")
        await dp.start_polling(bot)
    finally:
        lock_task.cancel()
        redis.delete("bot:polling:lock")
