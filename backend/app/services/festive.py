from datetime import date

from app.services.notifications.text import plural_uk

SEASON_START = (12, 1)
SEASON_END = (1, 14)


def is_new_year_season(day: date) -> bool:
    return (day.month, day.day) >= SEASON_START or (day.month, day.day) <= SEASON_END


def festive_season(mode: str, day: date) -> bool:
    mode = mode.strip().lower()
    if mode in ("on", "off"):
        return mode == "on"
    return is_new_year_season(day)


def new_year_greeting(day: date) -> str:
    if day.month != 12:
        return f"З Новим {day.year} роком!"
    days = (date(day.year + 1, 1, 1) - day).days
    if days == 1:
        return "Завтра Новий рік!"
    return f"До Нового року {days} {plural_uk(days, ('день', 'дні', 'днів'))}!"
