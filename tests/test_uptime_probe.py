import asyncio
from datetime import UTC

import httpx

from infra_uptime_probe import check_http, check_tls_expiry, notify_webhook
from infra_uptime_probe.cli import build_parser


def test_http_ok_and_fail():
    def ok(request):
        return httpx.Response(200)

    def bad(request):
        return httpx.Response(503)

    assert asyncio.run(check_http("https://example.com", transport=httpx.MockTransport(ok))).ok
    assert not asyncio.run(check_http("https://example.com", transport=httpx.MockTransport(bad))).ok


def test_tls_expiry():
    cert = {"notAfter": "Jan  1 00:00:00 2027 GMT"}
    from datetime import datetime

    outcome = check_tls_expiry(
        "https://example.com",
        min_days=14,
        connector=lambda h, p, t: cert,
        now=datetime(2026, 12, 1, tzinfo=UTC),
    )
    assert outcome.ok
    assert "expires in" in outcome.detail


def test_webhook_only_on_failure():
    def handler(request):
        return httpx.Response(200, json={"ok": True})

    async def scenario():
        from infra_uptime_probe import ProbeOutcome

        good = [ProbeOutcome("x", "http", True, "ok")]
        bad = [ProbeOutcome("x", "http", False, "down")]
        assert (
            await notify_webhook(
                "https://hooks.test/x", good, transport=httpx.MockTransport(handler)
            )
        )["notified"] is False
        assert (
            await notify_webhook(
                "https://hooks.test/x", bad, transport=httpx.MockTransport(handler)
            )
        )["notified"] is True

    asyncio.run(scenario())


def test_cli_parser():
    args = build_parser().parse_args(["https://example.com", "--webhook", "https://hooks.test/x"])
    assert args.tls_min_days == 14
