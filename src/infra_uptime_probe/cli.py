"""CLI for infra-uptime-probe."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from . import __version__
from .core import check_target, notify_webhook


def build_parser():
    p = argparse.ArgumentParser(
        prog="infra-uptime-probe",
        description="Probe HTTP, DNS, and TLS expiry and alert webhooks on failure.",
    )
    p.add_argument("urls", nargs="+")
    p.add_argument("--webhook", help="webhook URL notified on failure")
    p.add_argument("--tls-min-days", type=int, default=14)
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:

        async def run():
            outcomes = []
            for url in args.urls:
                outcomes.extend(await check_target(url, tls_min_days=args.tls_min_days))
            notification = None
            if args.webhook:
                notification = await notify_webhook(args.webhook, outcomes)
            return outcomes, notification

        outcomes, notification = asyncio.run(run())
        payload = {"outcomes": [o.to_dict() for o in outcomes], "notification": notification}
        if args.format == "json":
            print(json.dumps(payload, indent=2))
        else:
            for outcome in outcomes:
                mark = "ok" if outcome.ok else "FAIL"
                print(f"{mark} {outcome.kind} {outcome.target}: {outcome.detail}")
        return 1 if any(o.failed for o in outcomes) else 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
