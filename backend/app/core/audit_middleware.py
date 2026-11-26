import logging
from typing import Optional

from app.core.security import decode_token
from app.infrastructure.unit_of_work import UnitOfWork
from app.services.audit_service import AuditService, parsePayload, shouldLog

logger = logging.getLogger(__name__)

MAX_BODY_BYTES = 64 * 1024


class AuditMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = scope.get("path", "")

        if not shouldLog(method, path):
            await self.app(scope, receive, send)
            return

        body_chunks: list[bytes] = []
        total = 0
        truncated = False

        async def wrapped_receive():
            nonlocal total, truncated
            message = await receive()
            if message["type"] == "http.request":
                chunk = message.get("body", b"") or b""
                if not truncated:
                    if total + len(chunk) > MAX_BODY_BYTES:
                        body_chunks.append(chunk[: MAX_BODY_BYTES - total])
                        truncated = True
                    else:
                        body_chunks.append(chunk)
                    total += len(chunk)
            return message

        status_code = {"value": 0}

        async def wrapped_send(message):
            if message["type"] == "http.response.start":
                status_code["value"] = message.get("status", 0)
            await send(message)

        try:
            await self.app(scope, wrapped_receive, wrapped_send)
        finally:
            try:
                body_bytes = b"".join(body_chunks)
                headers = {
                    k.decode("latin-1").lower(): v.decode("latin-1")
                    for k, v in scope.get("headers", [])
                }
                user_id = _token_user_id(headers.get("authorization"))
                client = scope.get("client")
                ip = headers.get("x-real-ip") or (client[0] if client else None)
                query_bytes = scope.get("query_string", b"") or b""
                async with UnitOfWork() as uow:
                    audit = AuditService(uow)
                    user_email = await audit.user_email(user_id) if user_id else None
                    await audit.record(
                        user_id=user_id,
                        user_email=user_email,
                        method=method,
                        path=path,
                        status_code=status_code["value"],
                        payload=parsePayload(body_bytes),
                        query=query_bytes.decode("latin-1") if query_bytes else None,
                        ip_address=ip,
                        user_agent=headers.get("user-agent"),
                    )
            except Exception as exc:
                logger.warning("audit middleware failed: %s", exc)


def _token_user_id(auth: Optional[str]) -> Optional[int]:
    if not auth or not auth.lower().startswith("bearer "):
        return None
    try:
        user_id = decode_token(auth.split(" ", 1)[1].strip()).get("sub")
        return int(user_id) if user_id is not None else None
    except Exception:
        return None
