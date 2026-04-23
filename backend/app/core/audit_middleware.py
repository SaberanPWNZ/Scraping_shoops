import logging
from typing import Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.database import AsyncSessionLocal
from app.core.security import decode_token
from app.services.audit_service import parsePayload, recordEntry, shouldLog

logger = logging.getLogger(__name__)


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        body_bytes = b""
        if shouldLog(request.method, request.url.path):
            body_bytes = await request.body()

            delivered = False

            async def receive():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": body_bytes, "more_body": False}
                return {"type": "http.disconnect"}

            request._receive = receive

        response: Response = await call_next(request)

        if not shouldLog(request.method, request.url.path):
            return response

        try:
            user_id, user_email = await self._resolveUser(request)
            payload = parsePayload(body_bytes)
            ip = request.client.host if request.client else None
            ua = request.headers.get("user-agent")
            async with AsyncSessionLocal() as db:
                await recordEntry(
                    db,
                    user_id=user_id,
                    user_email=user_email,
                    method=request.method,
                    path=request.url.path,
                    status_code=response.status_code,
                    payload=payload,
                    query=str(request.url.query) if request.url.query else None,
                    ip_address=ip,
                    user_agent=ua,
                )
        except Exception as exc:
            logger.warning("audit middleware failed: %s", exc)

        return response

    async def _resolveUser(self, request: Request) -> tuple[Optional[int], Optional[str]]:
        auth = request.headers.get("authorization")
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
