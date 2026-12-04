from fastapi import Depends

from app.infrastructure.unit_of_work import UnitOfWork, get_uow
from app.services.audit_service import AuditService
from app.services.catalog_service import CatalogService
from app.services.ip_block_service import IPBlockService
from app.services.item_service import ItemService
from app.services.partner_domain_service import PartnerDomainService
from app.services.partner_report import PartnerReportService
from app.services.partner_service import PartnerService
from app.services.price_evidence import PriceEvidenceService
from app.services.scrape_progress import ScrapeProgress
from app.services.scrape_queue import ScrapeQueue
from app.services.scrape_sample_service import ScrapeSampleService
from app.services.stats_service import StatsService
from app.services.subscription_service import SubscriptionService
from app.services.task_service import TaskService
from app.services.user_service import UserService
from app.services.webhook_service import WebhookService
from app.tasks.queue import CeleryScrapeQueue


async def get_user_service(uow: UnitOfWork = Depends(get_uow)) -> UserService:
    return UserService(uow)


def get_scrape_queue() -> ScrapeQueue:
    return CeleryScrapeQueue()


async def get_partner_service(
    uow: UnitOfWork = Depends(get_uow), queue: ScrapeQueue = Depends(get_scrape_queue)
) -> PartnerService:
    return PartnerService(uow, queue)


async def get_partner_domain_service(uow: UnitOfWork = Depends(get_uow)) -> PartnerDomainService:
    return PartnerDomainService(uow)


async def get_partner_report_service(uow: UnitOfWork = Depends(get_uow)) -> PartnerReportService:
    return PartnerReportService(uow)


async def get_scrape_sample_service(uow: UnitOfWork = Depends(get_uow)) -> ScrapeSampleService:
    return ScrapeSampleService(uow)


async def get_price_evidence_service(uow: UnitOfWork = Depends(get_uow)) -> PriceEvidenceService:
    return PriceEvidenceService(uow)


async def get_catalog_service(uow: UnitOfWork = Depends(get_uow)) -> CatalogService:
    return CatalogService(uow)


async def get_item_service(
    uow: UnitOfWork = Depends(get_uow), queue: ScrapeQueue = Depends(get_scrape_queue)
) -> ItemService:
    return ItemService(uow, queue, ScrapeProgress())


async def get_task_service(
    uow: UnitOfWork = Depends(get_uow), queue: ScrapeQueue = Depends(get_scrape_queue)
) -> TaskService:
    return TaskService(uow, queue, refresh_monitor=ScrapeProgress())


async def get_webhook_service(uow: UnitOfWork = Depends(get_uow)) -> WebhookService:
    return WebhookService(uow)


async def get_subscription_service(uow: UnitOfWork = Depends(get_uow)) -> SubscriptionService:
    return SubscriptionService(uow)


async def get_audit_service(uow: UnitOfWork = Depends(get_uow)) -> AuditService:
    return AuditService(uow)


async def get_ip_block_service(uow: UnitOfWork = Depends(get_uow)) -> IPBlockService:
    return IPBlockService(uow)


async def get_stats_service(uow: UnitOfWork = Depends(get_uow)) -> StatsService:
    return StatsService(uow)
