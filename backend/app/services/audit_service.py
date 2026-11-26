import json
import logging
import re
from typing import List, Optional, Tuple

from app.domain.models.audit_log import AuditLog
from app.infrastructure.repositories.audit_repository import AuditFilter
from app.infrastructure.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)

_LOGGED_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_SKIP_PATH_PREFIXES = (
    "/auth/login",
    "/auth/refresh",
    "/auth/register",
    "/metrics",
    "/health",
)
_SENSITIVE_KEYS = {"password", "secret", "token", "access_token", "refresh_token"}
_MAX_PAYLOAD_BYTES = 2048
_API_PREFIX_RE = re.compile(r"^/api/v\d+")
_RESOURCE_RE = re.compile(r"^/(?P<resource>[a-z_-]+)(?:/(?P<resource_id>\d+))?(?:/(?P<sub>.*))?")


def shouldLog(method: str, path: str) -> bool:
    if method.upper() not in _LOGGED_METHODS:
        return False
    cleaned = _API_PREFIX_RE.sub("", path) or path
    return not any(cleaned.startswith(prefix) for prefix in _SKIP_PATH_PREFIXES)


def deriveAction(method: str, path: str) -> Tuple[str, Optional[str], Optional[int]]:
    cleaned = _API_PREFIX_RE.sub("", path) or path
    match = _RESOURCE_RE.match(cleaned)
    if not match:
        return f"{method.lower()}.unknown", None, None
    resource = match.group("resource")
    resource_id = match.group("resource_id")
    sub = match.group("sub")
    verb_map = {
        "POST": "create",
        "PUT": "update",
        "PATCH": "update",
        "DELETE": "delete",
    }
    verb = verb_map.get(method.upper(), method.lower())
    parts = [resource, sub.split("/")[0]] if sub else [resource]
    action = f"{'.'.join(p for p in parts if p)}.{verb}"
    return action, resource, int(resource_id) if resource_id else None


def maskPayload(data):
    if isinstance(data, dict):
        return {
            k: ("***" if k.lower() in _SENSITIVE_KEYS else maskPayload(v)) for k, v in data.items()
        }
    if isinstance(data, list):
        return [maskPayload(v) for v in data]
    return data


def parsePayload(body: bytes) -> Optional[dict]:
    if not body:
        return None
    try:
        truncated = body[:_MAX_PAYLOAD_BYTES]
        text = truncated.decode("utf-8", errors="replace")
        if len(body) > _MAX_PAYLOAD_BYTES:
            text += "...[truncated]"
        try:
            data = json.loads(text)
            return {"json": maskPayload(data)}
        except json.JSONDecodeError:
            return {"raw": text}
    except Exception as exc:
        logger.warning("audit: failed to parse payload: %s", exc)
        return None


class AuditService:
    def __init__(self, uow: UnitOfWork):
        self._uow = uow

    async def search(self, f: AuditFilter, skip: int, limit: int) -> Tuple[List[AuditLog], int]:
        return await self._uow.audit_logs.search(f, skip, limit)

    async def user_email(self, user_id: int) -> Optional[str]:
        user = await self._uow.users.get_by_id(user_id)
        return user.email if user else None

    async def record(
        self,
        *,
        user_id: Optional[int],
        user_email: Optional[str],
        method: str,
        path: str,
        status_code: int,
        payload: Optional[dict],
        query: Optional[str],
        ip_address: Optional[str],
        user_agent: Optional[str],
    ) -> None:
        action, resource_type, resource_id = deriveAction(method, path)
        self._uow.audit_logs.add(
            AuditLog(
                user_id=user_id,
                user_email=user_email,
                method=method.upper(),
                path=path[:500],
                status_code=status_code,
                action=action[:100],
                resource_type=resource_type[:50] if resource_type else None,
                resource_id=resource_id,
                payload=payload,
                query=(query or None) and query[:500],
                ip_address=(ip_address or None) and ip_address[:64],
                user_agent=(user_agent or None) and user_agent[:300],
            )
        )
        await self._uow.commit()
