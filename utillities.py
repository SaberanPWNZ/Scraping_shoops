import re
from datetime import datetime
from typing import Optional, Union, List, Dict


def get_article_from_title(title: str) -> Optional[str]:
    """
    Извлекает артикул из названия товара.

    Args:
        title: Название товара

    Returns:
        Артикул товара или None если не найден
    """
    if not title or "(" not in title:
        return None

    try:
        article = title.split("(")[1].replace(")", "").strip()
        return article if article else None
    except (IndexError, AttributeError):
        return None


def clean_price(price: Union[str, int, float]) -> str:
    """
    Очищает цену от нецифровых символов.

    Args:
        price: Цена в любом формате

    Returns:
        Строка с только цифрами
    """
    if price is None:
        return "0"
    return re.sub(r"\D", "", str(price))


def _clean_price(price_raw: Union[str, int, float, None]) -> float:
    """
    Преобразует цену в float, очищая от лишних символов.

    Args:
        price_raw: Сырая цена

    Returns:
        Цена как float
    """
    if not price_raw:
        return 0.0

    try:
        # Очищаем от неразрывных пробелов и обычных пробелов
        price_clean = re.sub(r"\xa0|\s", "", str(price_raw)).replace(",", ".")
        # Извлекаем только числа и точку
        price_clean = re.sub(r"[^\d.]", "", price_clean)
        return float(price_clean) if price_clean else 0.0
    except (ValueError, TypeError):
        return 0.0


def create_message(
    partner_name: str,
    price: float,
    article: str,
    time: datetime,
    price_prediction: bool,
) -> str:
    """
    Создает сообщение для Telegram бота.

    Args:
        partner_name: Название партнера
        price: Цена товара
        article: Артикул товара
        time: Время изменения цены
        price_prediction: True если цена выросла

    Returns:
        Отформатированное сообщение
    """
    formatted_time = time.strftime("%d.%m.%Y %H:%M")
    price_moving = "🔼ціна збільшилась" if price_prediction else "🔻ціна зменшилась"

    text = (
        f"<b>{partner_name}</b> - {price_moving}\n"
        f"<code>{article}</code> - "
        f"<b>{price:.2f} грн</b> "
        f"({formatted_time})"
    )
    return text


def custom_article_extractor(name: str, articles_dict: Dict[str, str]) -> Optional[str]:
    """
    Извлекает артикул из словаря или названия товара.

    Args:
        name: Название товара
        articles_dict: Словарь соответствий названий и артикулов

    Returns:
        Артикул товара
    """
    return articles_dict.get(name, get_article_from_title(name))


def check_length(lst: List[str]) -> bool:
    """
    Проверяет, что все элементы списка не пустые.

    Args:
        lst: Список строк для проверки

    Returns:
        True если все элементы не пустые
    """
    return all(item.strip() for item in lst)
