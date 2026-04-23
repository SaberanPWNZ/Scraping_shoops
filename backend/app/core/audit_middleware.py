import logging
from typing import Optional

from app.core.database import AsyncSessionLocal
from app.core.security import decode_token
from app.services.audit_service import parsePayload, recordEntry, shouldLog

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
                user_id, user_email = await self._resolveUser(headers.get("authorization"))
                payload = parsePayload(body_bytes)
                client = scope.get("client")
                ip = client[0] if client else None
                ua = headers.get("user-agent")
                query_bytes = scope.get("query_string", b"") or b""
                query = query_bytes.decode("latin-1") if query_bytes else None
                async with AsyncSessionLocal() as db:
                    await recordEntry(
                        db,
                        user_id=user_id,
                        user_email=user_email,
                        method=method,
                        path=path,
                        status_code=status_code["value"],
                        payload=payload,
                        query=query,
                        ip_address=ip,
                        user_agent=ua,
                    )
            except Exception as exc:
                logger.warning("audit middleware failed: %s", exc)

    async def _resolveUser(self, auth: Optional[str]) -> tuple[Optional[int], Optional[str]]:
        if not auth or not auth.lower().startswith("bearer "):
            return None, None
        token = auth.split(" ", 1)[1].strip()
        try:
            payload = decode_token(token)
            user_id = payload.get("sub")
            if user_id is None:
                return None, None
            user_id = int(user_id)
        except Exception:
            return None, None

        try:
            from app.infrastructure.repositories.user_repository import UserRepository

            async with AsyncSessionLocal() as db:
                repo = UserRepository(db)
                user = await repo.get_by_id(user_id)
                if user:
                    return user.id, user.email
        except Exception as exc:
            logger.warning("audit middleware: user lookup failed: %s", exc)
        return user_id, None
