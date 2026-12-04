from app.tasks.celery_app import BEAT_LABELS, celery_app

_WEEKDAYS = {
    "mon": "Щопонеділка",
    "tue": "Щовівторка",
    "wed": "Щосереди",
    "thu": "Щочетверга",
    "fri": "Щопʼятниці",
    "sat": "Щосуботи",
    "sun": "Щонеділі",
}
_WEEKDAY_NUMBERS = dict(zip("1234560", _WEEKDAYS.values(), strict=True))


def _weekday(day_of_week: str) -> str | None:
    day = day_of_week.strip().lower()[:3]
    return _WEEKDAYS.get(day) or _WEEKDAY_NUMBERS.get(day_of_week.strip())


def describe(schedule) -> str:
    minute = str(getattr(schedule, "_orig_minute", ""))
    hour = str(getattr(schedule, "_orig_hour", ""))
    weekly = all(
        str(getattr(schedule, attr, "*")) == "*"
        for attr in ("_orig_day_of_month", "_orig_month_of_year")
    )
    day = _weekday(str(getattr(schedule, "_orig_day_of_week", "*")))
    if weekly and day and hour.isdigit() and minute.isdigit():
        return f"{day} о {int(hour)}:{int(minute):02d}"
    daily = all(
        str(getattr(schedule, attr, "*")) == "*"
        for attr in ("_orig_day_of_week", "_orig_day_of_month", "_orig_month_of_year")
    )
    if daily and hour == "*" and minute.startswith("*/"):
        return f"Кожні {minute[2:]} хв"
    if daily and hour == "*" and minute.isdigit():
        return "Щогодини" if minute == "0" else f"Щогодини о :{int(minute):02d}"
    if daily and hour.isdigit() and minute.isdigit():
        return f"Щодня о {int(hour)}:{int(minute):02d}"
    return str(schedule)


def beat_overview(beat_schedule=None) -> list[dict]:
    entries = celery_app.conf.beat_schedule if beat_schedule is None else beat_schedule
    return [
        {
            "name": BEAT_LABELS.get(key, key),
            "task": entry["task"].rsplit(".", 1)[-1],
            "schedule": describe(entry["schedule"]),
        }
        for key, entry in entries.items()
    ]
