from app.infrastructure.unit_of_work import UnitOfWork


class StatsService:
    def __init__(self, uow: UnitOfWork):
        self._uow = uow

    async def dashboard(self) -> dict:
        return {
            "total_items": await self._uow.items.count_unique_articles(),
            "active_partners": await self._uow.partners.count_active(),
            "completed_tasks": await self._uow.tasks.count_completed(),
            "total_links": await self._uow.links.count_active(),
            "available_items": await self._uow.items.count_available(),
            "dumping_count": await self._uow.prices.count_dumping(),
        }
