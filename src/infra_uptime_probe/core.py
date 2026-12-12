"""Self-hosted HTTP, DNS, and TLS-expiry monitoring."""

from __future__ import annotations

import asyncio
import socket
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlparse

import httpx


@dataclass(frozen=True, slots=True)
class ProbeOutcome:
    target: str
    kind: str
    ok: bool
    detail: str = ""
    latency_ms: float = 0.0
    expires_at: str = ""

    @property
    def failed(self):
        return not self.ok

    def to_dict(self):
        return {
            "target": self.target,
            "kind": self.kind,
            "ok": self.ok,
            "detail": self.detail,
            "latency_ms": round(self.latency_ms, 3),
            "expires_at": self.expires_at,
        }


def check_dns(hostname, resolver=socket.gethostbyname):
    return resolver(hostname)


async def check_http(url, transport=None, timeout=10.0, expect_statuses=(200,)):
    import time

    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(
            transport=transport, timeout=timeout, follow_redirects=True
        ) as client:
            response = await client.get(url)
        elapsed = (time.perf_counter() - started) * 1000
        return ProbeOutcome(
            url,
            "http",
            response.status_code in expect_statuses,
            f"HTTP {response.status_code}",
            elapsed,
        )
    except httpx.HTTPError as exc:
        elapsed = (time.perf_counter() - started) * 1000
        return ProbeOutcome(url, "http", False, str(exc), elapsed)


def _default_tls_connector(hostname, port, timeout):
    context = ssl.create_default_context()
    with (
        socket.create_connection((hostname, port), timeout=timeout) as sock,
        context.wrap_socket(sock, server_hostname=hostname) as secure,
    ):
        return secure.getpeercert()


def check_tls_expiry(url, min_days=14, connector=_default_tls_connector, now=None, timeout=5.0):
    parsed = urlparse(url)
    host = parsed.hostname or url
    port = parsed.port or 443
    now = now or datetime.now(UTC)
    try:
        cert = connector(host, port, timeout)
        expires = datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=UTC)
    except Exception as exc:
        return ProbeOutcome(url, "tls", False, str(exc))
    remaining = (expires - now).days
    return ProbeOutcome(
        url,
        "tls",
        remaining >= int(min_days),
        f"expires in {remaining} days",
        expires_at=expires.isoformat(),
    )


async def check_target(url, transport=None, resolver=None, tls_connector=None, tls_min_days=14):
    outcomes = [await check_http(url, transport=transport)]
    parsed = urlparse(url)
    if parsed.hostname:
        try:
            address = check_dns(parsed.hostname, resolver=resolver or socket.gethostbyname)
            outcomes.append(ProbeOutcome(parsed.hostname, "dns", True, f"resolved {address}"))
        except Exception as exc:
            outcomes.append(ProbeOutcome(parsed.hostname, "dns", False, str(exc)))
    if parsed.scheme == "https":
        outcomes.append(
            await asyncio.to_thread(
                check_tls_expiry, url, tls_min_days, tls_connector or _default_tls_connector
            )
        )
    return outcomes


async def notify_webhook(url, outcomes, transport=None):
    failures = [o.to_dict() for o in outcomes if o.failed]
    if not failures:
        return {"notified": False, "failures": 0}
    payload = {"event": "uptime_probe.failure", "failures": failures}
    async with httpx.AsyncClient(transport=transport, timeout=10.0) as client:
        response = await client.post(url, json=payload)
        response.raise_for_status()
    return {"notified": True, "failures": len(failures)}
