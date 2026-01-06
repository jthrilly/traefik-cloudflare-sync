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

### Quick install (on Traefik host)

```bash
git clone https://github.com/yourusername/traefik-cloudflare-sync.git
cd traefik-cloudflare-sync
sudo ./install.sh
```

This will:
- Install [uv](https://docs.astral.sh/uv/) if not present
- Install the Python package via `uv tool install`
- Create `/etc/traefik-cloudflare-sync/env` for configuration
- Install systemd units
- Enable the path-based trigger (sync on config change)

Options:
```bash
# Use timer instead of path watcher
sudo ./install.sh --mode timer

# Use both (belt and suspenders)
sudo ./install.sh --mode both

# Install without enabling any service
sudo ./install.sh --mode none
```

### Manual install

```bash
# Install uv if you don't have it
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install as a tool
uv tool install .

# Or for development
uv sync
uv run traefik-cloudflare-sync --help
```

## Configuration

Edit `/etc/traefik-cloudflare-sync/env`:

```bash
# Required
CF_API_TOKEN=your-cloudflare-api-token-here
CLOUDFLARE_ZONE=example.com
TRAEFIK_CONFIG_PATH=/etc/traefik/conf.d/
```

The API token needs `Zone:DNS:Edit` permissions.

## Usage

### CLI commands

```bash
# Check detected LAN IP
traefik-cloudflare-sync detect-ip

# List routers in your config
traefik-cloudflare-sync list-routers /etc/traefik/conf.d/

# List hostnames that would be synced
traefik-cloudflare-sync list-hostnames /etc/traefik/conf.d/

# Preview sync (dry run)
traefik-cloudflare-sync sync /etc/traefik/conf.d/ \
  --zone morsontologica.com \
  --dry-run

# Sync DNS records
traefik-cloudflare-sync sync /etc/traefik/conf.d/ \
  --zone morsontologica.com

# List Cloudflare records
traefik-cloudflare-sync list-records --zone morsontologica.com
traefik-cloudflare-sync list-records --zone morsontologica.com --managed-only
```

### systemd

After installation, the service can be triggered in two ways:

**Path-based** (default): Syncs whenever files in `/etc/traefik/conf.d/` change.

```bash
# Status
systemctl status traefik-cloudflare-sync.path

# Logs
journalctl -u traefik-cloudflare-sync.service
```

**Timer-based**: Syncs every 5 minutes regardless of changes.

```bash
# Enable timer instead of/alongside path
systemctl enable --now traefik-cloudflare-sync.timer
```

**Manual trigger**:

```bash
systemctl start traefik-cloudflare-sync.service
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

Use `--no-prune` to disable deletion.

## Files

```
/etc/traefik-cloudflare-sync/env     # Configuration (API token, zone, paths)
/etc/systemd/system/
  traefik-cloudflare-sync.service    # Oneshot service
  traefik-cloudflare-sync.path       # Path watcher trigger
  traefik-cloudflare-sync.timer      # Timer trigger (alternative)
```

## Uninstall

```bash
sudo ./uninstall.sh
```

## License

MIT
