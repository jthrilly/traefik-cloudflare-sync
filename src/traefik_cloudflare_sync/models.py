"""Data models for traefik-cloudflare-sync."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DNSRecord:
    """Represents a DNS record to be created/updated in Cloudflare."""

    hostname: str
    ip_address: str
    proxied: bool = False
    record_type: str = "A"
    ttl: int = 1  # 1 = automatic

    @property
    def name(self) -> str:
        """Return the record name (hostname without the zone)."""
        return self.hostname


@dataclass(frozen=True)
class TraefikRouter:
    """Represents a parsed Traefik router configuration."""

    name: str
    hostnames: list[str]
    middlewares: list[str]
    priority: int = 0

    def uses_middleware(self, middleware_name: str) -> bool:
        """Check if this router uses a specific middleware."""
        return middleware_name in self.middlewares
