import json
import logging

from app.services.ip_block_service import is_blocked

logger = logging.getLogger(__name__)


class IPBlockMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {
            k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])
        }
        client = scope.get("client")
        ip = headers.get("x-real-ip") or (client[0] if client else None)

        if ip and await is_blocked(ip):
            body = json.dumps({"detail": "Access denied"}).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 403,
                    "headers": [(b"content-type", b"application/json")],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        await self.app(scope, receive, send)
