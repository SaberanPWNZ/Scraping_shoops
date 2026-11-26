"""Observer: scrapers publish events; notifiers subscribe without the publisher knowing them."""

import logging
from collections import defaultdict
from typing import Any, Awaitable, Callable, Optional

logger = logging.getLogger(__name__)

Handler = Callable[[Any], Awaitable[None]]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict = defaultdict(list)

    def subscribe(self, event_type: type, handler: Handler) -> None:
        self._handlers[event_type].append(handler)

    async def publish(self, event: Any) -> None:
        for handler in self._handlers[type(event)]:
            try:
                await handler(event)
            except Exception as exc:
                logger.warning(
                    "event handler %s failed for %s: %s",
                    getattr(handler, "__name__", handler),
                    type(event).__name__,
                    exc,
                )


_default_bus: Optional[EventBus] = None


def get_event_bus() -> EventBus:
    """The bus with Telegram and webhook notifiers attached."""
    global _default_bus
    if _default_bus is None:
        from app.services.notifications import telegram, webhooks

        bus = EventBus()
        telegram.register(bus)
        webhooks.register(bus)
        _default_bus = bus
    return _default_bus
