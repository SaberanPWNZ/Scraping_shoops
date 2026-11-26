from typing import Optional

from app.services.notifications.events import LinkContext


async def build_link_context(uow, link, url: Optional[str] = None) -> LinkContext:
    item = await uow.items.get_by_id(link.item_id)
    partner = await uow.partners.get_by_id(link.partner_id)
    return LinkContext(
        item_id=link.item_id,
        item_name=item.name if item else str(link.item_id),
        partner_id=link.partner_id,
        partner_name=partner.name if partner else str(link.partner_id),
        article=link.partner_article,
        url=url or link.partner_url,
        rrp=item.rrp_price if item else None,
    )
