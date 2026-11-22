import hashlib
import hmac
import json
import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.url_safety import safe_async_client
from app.domain.models.webhook import Webhook

logger = logging.getLogger(__name__)


async def dispatch_webhooks(
    db: AsyncSession,
    event_type: str,
    payload: dict,
) -> None:
    filter_col = {
        "price_change": Webhook.on_price_change,
        "availability_change": Webhook.on_availability_change,
    }.get(event_type)

    if not filter_col:
        return

    result = await db.execute(
        select(Webhook).where(Webhook.is_active.is_(True), filter_col.is_(True))
    )
    hooks = result.scalars().all()
    if not hooks:
        return

    body = json.dumps({"event": event_type, **payload}, default=str, ensure_ascii=False)

    async with safe_async_client(timeout=10) as client:
        for hook in hooks:
            headers = {"Content-Type": "application/json"}
            if hook.secret:
                sig = hmac.new(hook.secret.encode(), body.encode(), hashlib.sha256).hexdigest()
                headers["X-Webhook-Signature"] = sig
            try:
                resp = await client.post(hook.url, content=body, headers=headers)
                logger.debug("Webhook %s -> %s status=%s", hook.id, hook.url, resp.status_code)
            except Exception as exc:
                logger.warning("Webhook %s -> %s failed: %s", hook.id, hook.url, exc)
