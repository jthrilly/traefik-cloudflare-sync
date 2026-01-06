"""Cloudflare DNS API client."""

import os
from dataclasses import dataclass, field

import cloudflare

from .models import DNSRecord

MANAGED_COMMENT = "Managed by traefik-cloudflare-sync"


@dataclass
class SyncResult:
    """Result of a DNS sync operation."""

    created: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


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
            Dict mapping hostname to record details (including 'id', 'content', 'proxied', 'comment')
        """
        records: dict[str, dict] = {}
        for record in self._client.dns.records.list(zone_id=self.zone_id, type=record_type):
            records[record.name] = {
                "id": record.id,
                "content": record.content,
                "proxied": record.proxied,
                "ttl": record.ttl,
                "comment": getattr(record, "comment", None),
            }
        return records

    def get_managed_records(self, record_type: str = "A") -> dict[str, dict]:
        """
        Get DNS records that were created by this tool.

        Returns:
            Dict mapping hostname to record details, filtered to only
            records with our managed comment.
        """
        all_records = self.get_existing_records(record_type)
        return {
            hostname: details
            for hostname, details in all_records.items()
            if details.get("comment") == MANAGED_COMMENT
        }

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
            comment=MANAGED_COMMENT,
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
            comment=MANAGED_COMMENT,
        )

    def delete_record(self, record_id: str) -> None:
        """Delete a DNS record."""
        self._client.dns.records.delete(
            dns_record_id=record_id,
            zone_id=self.zone_id,
        )

    def sync_records(
        self,
        records: list[DNSRecord],
        dry_run: bool = False,
        prune: bool = True,
    ) -> SyncResult:
        """
        Sync a list of DNS records to Cloudflare.

        Creates new records if they don't exist, updates existing records if
        the content or proxied status differs. Optionally prunes records that
        were previously managed but are no longer in the desired state.

        Args:
            records: List of DNSRecord objects to sync
            dry_run: If True, don't make any changes, just report what would happen
            prune: If True, delete managed records not in the current list

        Returns:
            SyncResult with lists of created, updated, unchanged, deleted, and errored hostnames
        """
        result = SyncResult()

        # Get existing records for comparison
        existing = self.get_existing_records()
        managed = self.get_managed_records()

        # Track which hostnames we want to exist
        desired_hostnames = {r.hostname for r in records}

        # Create/update records
        for record in records:
            try:
                if record.hostname in existing:
                    existing_record = existing[record.hostname]
                    # Check if update needed
                    needs_update = (
                        existing_record["content"] != record.ip_address
                        or existing_record["proxied"] != record.proxied
                        or existing_record.get("comment") != MANAGED_COMMENT
                    )
                    if needs_update:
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

        # Prune records that are managed but no longer desired
        if prune:
            for hostname, details in managed.items():
                if hostname not in desired_hostnames:
                    try:
                        if not dry_run:
                            self.delete_record(details["id"])
                        result.deleted.append(hostname)
                    except Exception as e:
                        result.errors.append(f"{hostname} (delete): {e}")

        return result
