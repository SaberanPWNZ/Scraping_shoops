"""Guards against SSRF: the server only talks to public internet hosts on behalf of users.

User-supplied URLs (tracked products, partner links, webhooks) are fetched or posted to by the
backend, which sits next to Redis, Postgres and other services on the Docker network.
"""

import asyncio
import ipaddress
import socket
from typing import Annotated
from urllib.parse import urlsplit

import httpx
from pydantic import AfterValidator

_ALLOWED_SCHEMES = ("http", "https")


class UnsafeURLError(ValueError):
    pass


class UnsafeRequestError(httpx.RequestError):
    pass


def _check_ip(host: str, ip: str) -> None:
    addr = ipaddress.ip_address(ip.split("%", 1)[0])
    if not addr.is_global or addr.is_multicast:
        raise UnsafeURLError(f"{host} resolves to a non-public address")


def _split(url: str):
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in _ALLOWED_SCHEMES:
        raise UnsafeURLError("URL must start with http:// or https://")
    if not parts.hostname:
        raise UnsafeURLError("URL has no host")
    if parts.username or parts.password:
        raise UnsafeURLError("URL must not contain credentials")
    return parts


def validate_url_syntax(url: str) -> str:
    """Cheap check for API input (no DNS); the authoritative check runs when the URL is fetched."""
    host = _split(url).hostname.lower()
    if host == "localhost" or "." not in host:
        raise UnsafeURLError("URL must point to a public internet host")
    try:
        is_ip_literal = bool(ipaddress.ip_address(host))
    except ValueError:
        is_ip_literal = False
    if is_ip_literal:
        _check_ip(host, host)
    return url.strip()


PublicURL = Annotated[str, AfterValidator(validate_url_syntax)]


def _resolve(host: str, port: int) -> list:
    try:
        return [info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
    except socket.gaierror as exc:
        raise UnsafeURLError(f"cannot resolve {host}") from exc


def validate_public_url(url: str) -> str:
    """Raise UnsafeURLError unless every address the URL's host resolves to is public."""
    parts = _split(url)
    port = parts.port or (443 if parts.scheme.lower() == "https" else 80)
    for ip in _resolve(parts.hostname, port):
        _check_ip(parts.hostname, ip)
    return url.strip()


async def avalidate_public_url(url: str) -> str:
    return await asyncio.to_thread(validate_public_url, url)


async def _guard_request(request: httpx.Request) -> None:
    # Runs for the first request and for every redirect httpx follows
    try:
        await avalidate_public_url(str(request.url))
    except UnsafeURLError as exc:
        raise UnsafeRequestError(f"blocked unsafe URL: {exc}", request=request) from exc


def safe_async_client(**kwargs) -> httpx.AsyncClient:
    hooks = kwargs.pop("event_hooks", {}) or {}
    hooks.setdefault("request", []).insert(0, _guard_request)
    return httpx.AsyncClient(event_hooks=hooks, **kwargs)
