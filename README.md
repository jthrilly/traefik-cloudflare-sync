# traefik-cloudflare-sync

Automatically sync Traefik router configurations to Cloudflare DNS records.

## Purpose

When running Traefik as a reverse proxy with Cloudflare, you may want certain services to be accessible only from your LAN. This tool:

1. Parses your Traefik dynamic configuration
2. Finds routers using a specific middleware (default: `local-only`)
3. Creates/updates Cloudflare DNS A records pointing to your Traefik LAN IP with proxying **disabled**

This means LAN clients resolve directly to your Traefik instance (and see their real LAN IP), while external clients can't reach the service at all.

## Installation

```bash
# Using pip
pip install -e .

# Using uv
uv pip install -e .
```

## Configuration

Set your Cloudflare API token:

```bash
export CF_API_TOKEN="your-token-here"
```

The token needs `Zone:DNS:Edit` permissions for your zone.

## Usage

### List routers in your config

```bash
traefik-cloudflare-sync list-routers /etc/traefik/conf.d/
```

### List hostnames that would be synced

```bash
traefik-cloudflare-sync list-hostnames /etc/traefik/conf.d/
```

### Preview sync (dry run)

```bash
traefik-cloudflare-sync sync /etc/traefik/conf.d/ \
  --zone morsontologica.com \
  --ip 192.168.1.100 \
  --dry-run
```

### Sync DNS records

```bash
traefik-cloudflare-sync sync /etc/traefik/conf.d/ \
  --zone morsontologica.com \
  --ip 192.168.1.100
```

### List existing Cloudflare records

```bash
traefik-cloudflare-sync list-records --zone morsontologica.com
```

## Options

- `--middleware, -m`: Middleware name to filter by (default: `local-only`)
- `--zone, -z`: Cloudflare zone name
- `--ip, -i`: IP address for DNS records (your Traefik LAN IP)
- `--dry-run, -n`: Preview changes without applying them
- `--api-token`: Cloudflare API token (or use `CF_API_TOKEN` env var)

## Automation

### Run on config changes (systemd path unit)

Create `/etc/systemd/system/traefik-dns-sync.path`:

```ini
[Unit]
Description=Watch Traefik config for changes

[Path]
PathModified=/etc/traefik/conf.d/

[Install]
WantedBy=multi-user.target
```

Create `/etc/systemd/system/traefik-dns-sync.service`:

```ini
[Unit]
Description=Sync Traefik config to Cloudflare DNS

[Service]
Type=oneshot
Environment=CF_API_TOKEN=your-token-here
ExecStart=/usr/local/bin/traefik-cloudflare-sync sync /etc/traefik/conf.d/ --zone example.com --ip 192.168.1.100
```

Enable with:

```bash
systemctl enable --now traefik-dns-sync.path
```

### Run on a schedule (cron)

```cron
*/5 * * * * CF_API_TOKEN=your-token /usr/local/bin/traefik-cloudflare-sync sync /etc/traefik/conf.d/ --zone example.com --ip 192.168.1.100
```

## License

MIT
