import hashlib
import hmac
import json
import logging
from typing import Callable, List, Optional

from app.core.url_safety import safe_async_client
from app.domain.models.webhook import Webhook
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.errors import NotFoundError

logger = logging.getLogger(__name__)


def sign(secret: str, body: str) -> str:
    return hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()


class WebhookService:
    def __init__(self, uow: UnitOfWork, client_factory: Callable = safe_async_client):
        self._uow = uow
        self._client_factory = client_factory

    async def list(self, user_id: int) -> List[Webhook]:
        return await self._uow.webhooks.for_user(user_id)

    async def _own(self, user_id: int, webhook_id: int) -> Webhook:
        webhook = await self._uow.webhooks.get_by_id(webhook_id)
        if not webhook or webhook.user_id != user_id:
            raise NotFoundError("Webhook not found")
        return webhook

    async def create(
        self,
        user_id: int,
        url: str,
        secret: Optional[str],
        on_price_change: bool,
        on_availability_change: bool,
    ) -> Webhook:
        webhook = self._uow.webhooks.add(
            Webhook(
                user_id=user_id,
                url=url,
                secret=secret,
                on_price_change=on_price_change,
                on_availability_change=on_availability_change,
            )
        )
        await self._uow.commit()
        await self._uow.refresh(webhook)
        return webhook

    async def update(self, user_id: int, webhook_id: int, changes: dict) -> Webhook:
        webhook = await self._own(user_id, webhook_id)
        for field, value in changes.items():
            setattr(webhook, field, value)
        await self._uow.commit()
        await self._uow.refresh(webhook)
        return webhook

    async def delete(self, user_id: int, webhook_id: int) -> None:
        await self._uow.webhooks.remove(await self._own(user_id, webhook_id))
        await self._uow.commit()

    async def dispatch(self, event_type: str, payload: dict) -> None:
        hooks = await self._uow.webhooks.subscribed_to(event_type)
        if not hooks:
            return

        body = json.dumps({"event": event_type, **payload}, default=str, ensure_ascii=False)
        async with self._client_factory(timeout=10) as client:
            for hook in hooks:
                headers = {"Content-Type": "application/json"}
                if hook.secret:
                    headers["X-Webhook-Signature"] = sign(hook.secret, body)
                try:
                    resp = await client.post(hook.url, content=body, headers=headers)
                    logger.debug("Webhook %s -> %s status=%s", hook.id, hook.url, resp.status_code)
                except Exception as exc:
                    logger.warning("Webhook %s -> %s failed: %s", hook.id, hook.url, exc)
