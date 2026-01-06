"""Command-line interface for traefik-cloudflare-sync."""

from pathlib import Path

import click

from .cloudflare_client import CloudflareClient
from .models import DNSRecord
from .traefik import get_local_only_hostnames, parse_traefik_config


@click.group()
@click.version_option()
def main() -> None:
    """Sync Traefik router configurations to Cloudflare DNS records."""
    pass


@main.command()
@click.argument("config_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--middleware",
    "-m",
    default="local-only",
    help="Middleware name to filter routers by (default: local-only)",
)
def list_routers(config_path: Path, middleware: str) -> None:
    """List all routers and their hostnames from Traefik configuration."""
    routers = parse_traefik_config(config_path)

    if not routers:
        click.echo("No routers found in configuration.")
        return

    for router in routers:
        uses_target = router.uses_middleware(middleware)
        marker = "→ LOCAL" if uses_target else ""
        click.echo(f"\n{router.name}:")
        click.echo(f"  Hostnames: {', '.join(router.hostnames)}")
        click.echo(f"  Middlewares: {', '.join(router.middlewares) or '(none)'}")
        if marker:
            click.echo(f"  {marker}")


@main.command()
@click.argument("config_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--middleware",
    "-m",
    default="local-only",
    help="Middleware name to filter routers by (default: local-only)",
)
def list_hostnames(config_path: Path, middleware: str) -> None:
    """List hostnames that would get local-only DNS records."""
    hostnames = get_local_only_hostnames(config_path, middleware)

    if not hostnames:
        click.echo(f"No hostnames found using middleware '{middleware}'.")
        return

    click.echo(f"Hostnames using '{middleware}' middleware:")
    for hostname in sorted(hostnames):
        click.echo(f"  {hostname}")


@main.command()
@click.argument("config_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--zone",
    "-z",
    required=True,
    help="Cloudflare zone name (e.g., example.com)",
)
@click.option(
    "--ip",
    "-i",
    required=True,
    help="IP address to point records to (your Traefik LAN IP)",
)
@click.option(
    "--middleware",
    "-m",
    default="local-only",
    help="Middleware name to filter routers by (default: local-only)",
)
@click.option(
    "--dry-run",
    "-n",
    is_flag=True,
    help="Show what would be done without making changes",
)
@click.option(
    "--api-token",
    envvar=["CF_API_TOKEN", "CLOUDFLARE_API_TOKEN"],
    help="Cloudflare API token (or set CF_API_TOKEN env var)",
)
def sync(
    config_path: Path,
    zone: str,
    ip: str,
    middleware: str,
    dry_run: bool,
    api_token: str | None,
) -> None:
    """
    Sync local-only hostnames to Cloudflare as DNS-only A records.

    Reads Traefik configuration, finds routers using the specified middleware,
    and creates/updates Cloudflare DNS records pointing to the specified IP
    with proxying disabled.
    """
    # Get hostnames from Traefik config
    hostnames = get_local_only_hostnames(config_path, middleware)

    if not hostnames:
        click.echo(f"No hostnames found using middleware '{middleware}'.")
        return

    click.echo(f"Found {len(hostnames)} hostname(s) to sync:")
    for hostname in sorted(hostnames):
        click.echo(f"  {hostname} → {ip}")

    if dry_run:
        click.echo("\n[DRY RUN] No changes will be made.")

    # Create DNS records
    records = [
        DNSRecord(hostname=hostname, ip_address=ip, proxied=False) for hostname in hostnames
    ]

    # Sync to Cloudflare
    try:
        client = CloudflareClient(api_token=api_token, zone_name=zone)
        result = client.sync_records(records, dry_run=dry_run)
    except ValueError as e:
        raise click.ClickException(str(e))

    # Report results
    click.echo("")
    if result.created:
        action = "Would create" if dry_run else "Created"
        click.echo(f"{action} {len(result.created)} record(s):")
        for hostname in result.created:
            click.echo(f"  + {hostname}")

    if result.updated:
        action = "Would update" if dry_run else "Updated"
        click.echo(f"{action} {len(result.updated)} record(s):")
        for hostname in result.updated:
            click.echo(f"  ~ {hostname}")

    if result.unchanged:
        click.echo(f"Unchanged: {len(result.unchanged)} record(s)")

    if result.errors:
        click.echo(f"Errors ({len(result.errors)}):")
        for error in result.errors:
            click.echo(f"  ! {error}")
        raise SystemExit(1)


@main.command()
@click.option(
    "--zone",
    "-z",
    required=True,
    help="Cloudflare zone name (e.g., example.com)",
)
@click.option(
    "--api-token",
    envvar=["CF_API_TOKEN", "CLOUDFLARE_API_TOKEN"],
    help="Cloudflare API token (or set CF_API_TOKEN env var)",
)
def list_records(zone: str, api_token: str | None) -> None:
    """List existing A records in Cloudflare zone."""
    try:
        client = CloudflareClient(api_token=api_token, zone_name=zone)
        records = client.get_existing_records("A")
    except ValueError as e:
        raise click.ClickException(str(e))

    if not records:
        click.echo(f"No A records found in zone '{zone}'.")
        return

    click.echo(f"A records in '{zone}':")
    for hostname, details in sorted(records.items()):
        proxied = "proxied" if details["proxied"] else "DNS only"
        click.echo(f"  {hostname} → {details['content']} ({proxied})")


if __name__ == "__main__":
    main()
