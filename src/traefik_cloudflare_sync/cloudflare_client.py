"""Cloudflare DNS API client."""

import os
from dataclasses import dataclass

import cloudflare

from .models import DNSRecord


@dataclass
class SyncResult:
    """Result of a DNS sync operation."""

    created: list[str]
    updated: list[str]
    unchanged: list[str]
    errors: list[str]


class CloudflareClient:
    """Client for managing Cloudflare DNS records."""

    def __init__(self, api_token: str | None = None, zone_name: str | None = None):
        """
        Initialize the Cloudflare client.

        Args:
            api_token: Cloudflare API token. If not provided, reads from
                      CF_API_TOKEN or CLOUDFLARE_API_TOKEN environment variable.
            zone_name: The DNS zone name (e.g., "example.com")
        """
        self.api_token = api_token or os.environ.get(
            "CF_API_TOKEN", os.environ.get("CLOUDFLARE_API_TOKEN", "")
        )
        if not self.api_token:
            raise ValueError(
                "Cloudflare API token required. Set CF_API_TOKEN or CLOUDFLARE_API_TOKEN "
                "environment variable, or pass api_token parameter."
            )

        self.zone_name = zone_name
        self._client = cloudflare.Cloudflare(api_token=self.api_token)
        self._zone_id: str | None = None

    @property
    def zone_id(self) -> str:
        """Get the zone ID, fetching it if necessary."""
        if self._zone_id is None:
            if not self.zone_name:
                raise ValueError("zone_name must be set before accessing zone_id")
            self._zone_id = self._get_zone_id(self.zone_name)
        return self._zone_id

    def _get_zone_id(self, zone_name: str) -> str:
        """Look up the zone ID for a given zone name."""
        zones = self._client.zones.list(name=zone_name)
        zone_list = list(zones)
        if not zone_list:
            raise ValueError(f"Zone '{zone_name}' not found in Cloudflare account")
        return zone_list[0].id

    def get_existing_records(self, record_type: str = "A") -> dict[str, dict]:
        """
        Get all existing DNS records of the specified type.

        Returns:
            Dict mapping hostname to record details (including 'id', 'content', 'proxied')
        """
        records: dict[str, dict] = {}
        for record in self._client.dns.records.list(zone_id=self.zone_id, type=record_type):
            records[record.name] = {
                "id": record.id,
                "content": record.content,
                "proxied": record.proxied,
                "ttl": record.ttl,
            }
        return records

    def create_record(self, record: DNSRecord) -> str:
        """
        Create a new DNS record.

        Returns:
            The ID of the created record
        """
        result = self._client.dns.records.create(
            zone_id=self.zone_id,
            name=record.hostname,
            type=record.record_type,
            content=record.ip_address,
            proxied=record.proxied,
            ttl=record.ttl,
            comment="Managed by traefik-cloudflare-sync",
        )
        return result.id

    def update_record(self, record_id: str, record: DNSRecord) -> None:
        """Update an existing DNS record."""
        self._client.dns.records.update(
            dns_record_id=record_id,
            zone_id=self.zone_id,
            name=record.hostname,
            type=record.record_type,
            content=record.ip_address,
            proxied=record.proxied,
            ttl=record.ttl,
            comment="Managed by traefik-cloudflare-sync",
        )

    def sync_records(self, records: list[DNSRecord], dry_run: bool = False) -> SyncResult:
        """
        Sync a list of DNS records to Cloudflare.

        Creates new records if they don't exist, updates existing records if
        the content or proxied status differs.

        Args:
            records: List of DNSRecord objects to sync
            dry_run: If True, don't make any changes, just report what would happen

        Returns:
            SyncResult with lists of created, updated, unchanged, and errored hostnames
        """
        result = SyncResult(created=[], updated=[], unchanged=[], errors=[])

        # Get existing records for comparison
        existing = self.get_existing_records()

        for record in records:
            try:
                if record.hostname in existing:
                    existing_record = existing[record.hostname]
                    # Check if update needed
                    if (
                        existing_record["content"] != record.ip_address
                        or existing_record["proxied"] != record.proxied
                    ):
                        if not dry_run:
                            self.update_record(existing_record["id"], record)
                        result.updated.append(record.hostname)
                    else:
                        result.unchanged.append(record.hostname)
                else:
                    if not dry_run:
                        self.create_record(record)
                    result.created.append(record.hostname)
            except Exception as e:
                result.errors.append(f"{record.hostname}: {e}")

        return result
