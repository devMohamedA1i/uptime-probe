"""HTTP/DNS/TLS uptime probing with webhook alerts."""

from .core import (
    ProbeOutcome,
    check_dns,
    check_http,
    check_target,
    check_tls_expiry,
    notify_webhook,
)

__version__ = "0.1.0"
__all__ = [
    "ProbeOutcome",
    "check_dns",
    "check_http",
    "check_target",
    "check_tls_expiry",
    "notify_webhook",
]
