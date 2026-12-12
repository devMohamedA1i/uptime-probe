# infra-uptime-probe

Self-hosted HTTP, DNS, and TLS-expiry monitor sending webhook alerts on outages or expiring certificates.

Built in Python for DevOps, application security, and backend infrastructure—container-ready, auditable, and tested offline.

## Problem

Small services rarely need a hosted uptime SaaS, but they do need expiry warnings and outage alerts. This probe runs anywhere, checks three failure modes, and posts structured failures to a webhook.

## Quickstart

1. Install:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

2. Probe targets:

```bash
infra-uptime-probe https://example.com https://api.example.com --tls-min-days 21
```

3. Alert a webhook on failure:

```bash
infra-uptime-probe https://example.com --webhook https://hooks.example.com/uptime --format json
```

## Architecture

`check_target` combines an HTTP status probe, DNS resolution, and TLS expiry (HTTPS only). Outcomes carry latency/detail; `notify_webhook` posts only when at least one outcome failed.

## Usage

```python
import asyncio
from infra_uptime_probe import check_target

outcomes = asyncio.run(check_target("https://example.com"))
print([(o.kind, o.ok) for o in outcomes])
```

CLI flags: positional `urls`, `--webhook`, `--tls-min-days`, and `--format {text,json}`.

## License

Apache-2.0. See [LICENSE](LICENSE).
