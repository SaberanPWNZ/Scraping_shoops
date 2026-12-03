from datetime import datetime

from app.domain.models.item import ScrapingTask
from app.services.scrape_progress import RefreshState

RESET_TASK_NAME = "Скидання завислого оновлення цін"
RESET_TASK_URL = "refresh-reset"


def reset_record(
    state: RefreshState, note: str, now: datetime, user_id: int | None = None
) -> ScrapingTask:
    started = state.started()
    ran = f"тривав {int((now - started).total_seconds()) // 60} хв, " if started else ""
    return ScrapingTask(
        name=RESET_TASK_NAME,
        url=RESET_TASK_URL,
        status="reset",
        created_by_id=user_id,
        items_found=state.done,
        error_message=f"{note}: {ran}оброблено {state.done} / {state.total}",
        created_at=now,
        completed_at=now,
    )
