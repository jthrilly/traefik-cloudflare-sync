# traefik-cloudflare-sync

Automatically sync Traefik router configurations to Cloudflare DNS records.

## Purpose

When running Traefik as a reverse proxy with Cloudflare, you may want certain services to be accessible only from your LAN. This tool:

1. Parses your Traefik dynamic configuration
2. Finds routers using a specific middleware (default: `local-only`)
3. Creates/updates Cloudflare DNS A records pointing to your Traefik LAN IP with proxying **disabled**
4. Prunes (deletes) records it previously created that are no longer in your config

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

### Check detected LAN IP

```bash
# Auto-detect from default route
traefik-cloudflare-sync detect-ip

# From specific interface
traefik-cloudflare-sync detect-ip --interface eth0
```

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
# With auto-detected IP
traefik-cloudflare-sync sync /etc/traefik/conf.d/ \
  --zone morsontologica.com \
  --dry-run

# With explicit IP
traefik-cloudflare-sync sync /etc/traefik/conf.d/ \
  --zone morsontologica.com \
  --ip 192.168.1.100 \
  --dry-run

# With IP from specific interface
traefik-cloudflare-sync sync /etc/traefik/conf.d/ \
  --zone morsontologica.com \
  --interface eth0 \
  --dry-run
```

### Sync DNS records

```bash
traefik-cloudflare-sync sync /etc/traefik/conf.d/ \
  --zone morsontologica.com
```

### List existing Cloudflare records

```bash
# All A records
traefik-cloudflare-sync list-records --zone morsontologica.com

# Only records managed by this tool
traefik-cloudflare-sync list-records --zone morsontologica.com --managed-only
```

## Options

### sync command

| Option | Description |
|--------|-------------|
| `--zone, -z` | Cloudflare zone name (required) |
| `--ip, -i` | IP address for DNS records (auto-detected if omitted) |
| `--interface, -I` | Network interface to get IP from |
| `--middleware, -m` | Middleware name to filter by (default: `local-only`) |
| `--dry-run, -n` | Preview changes without applying |
| `--no-prune` | Don't delete records no longer in config |
| `--api-token` | Cloudflare API token (or use env var) |

## How pruning works

Records created by this tool are tagged with a comment: `Managed by traefik-cloudflare-sync`. 

When you run `sync`:
- Records matching hostnames in your config are created/updated
- Records with our tag that are **not** in your config are deleted
- Records without our tag are never touched

This means you can safely have manually-managed records alongside auto-synced ones.

Use `--no-prune` if you want to disable deletion.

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
ExecStart=/usr/local/bin/traefik-cloudflare-sync sync /etc/traefik/conf.d/ --zone example.com
```

Enable with:

```bash
systemctl enable --now traefik-dns-sync.path
```

### Run on a schedule (cron)

```cron
*/5 * * * * CF_API_TOKEN=your-token /usr/local/bin/traefik-cloudflare-sync sync /etc/traefik/conf.d/ --zone example.com
```

## License

MIT
