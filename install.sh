#!/usr/bin/env bash
set -euo pipefail

# traefik-cloudflare-sync installation script

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_PREFIX="${INSTALL_PREFIX:-/usr/local}"
CONFIG_DIR="/etc/traefik-cloudflare-sync"
SYSTEMD_DIR="/etc/systemd/system"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

info() { echo -e "${GREEN}[INFO]${NC} $*"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*" >&2; }

check_root() {
    if [[ $EUID -ne 0 ]]; then
        error "This script must be run as root (or with sudo)"
        exit 1
    fi
}

check_dependencies() {
    if ! command -v python3 &> /dev/null; then
        error "python3 is required but not installed"
        exit 1
    fi
}

install_uv() {
    if command -v uv &> /dev/null; then
        info "uv is already installed"
        return
    fi

    info "Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh

    # Add to path for this session
    export PATH="$HOME/.local/bin:$PATH"

    if ! command -v uv &> /dev/null; then
        error "Failed to install uv"
        exit 1
    fi
}

install_package() {
    info "Installing Python package with uv..."

    # Install the package system-wide
    uv tool install "$SCRIPT_DIR" --force

    # Create symlink to make it available system-wide
    local uv_bin
    uv_bin="$(uv tool dir)/bin/traefik-cloudflare-sync"

    if [[ -f "$uv_bin" ]]; then
        ln -sf "$uv_bin" "${INSTALL_PREFIX}/bin/traefik-cloudflare-sync"
        info "Created symlink at ${INSTALL_PREFIX}/bin/traefik-cloudflare-sync"
    else
        # Try alternative location
        uv_bin="$HOME/.local/bin/traefik-cloudflare-sync"
        if [[ -f "$uv_bin" ]]; then
            ln -sf "$uv_bin" "${INSTALL_PREFIX}/bin/traefik-cloudflare-sync"
            info "Created symlink at ${INSTALL_PREFIX}/bin/traefik-cloudflare-sync"
        else
            warn "Could not find installed binary, checking PATH..."
            if command -v traefik-cloudflare-sync &> /dev/null; then
                info "Package is available in PATH"
            else
                warn "You may need to add ~/.local/bin to your PATH"
            fi
        fi
    fi
}

install_config() {
    info "Setting up configuration directory..."

    mkdir -p "$CONFIG_DIR"
    chmod 750 "$CONFIG_DIR"

    if [[ ! -f "$CONFIG_DIR/env" ]]; then
        cp "$SCRIPT_DIR/systemd/env.example" "$CONFIG_DIR/env"
        chmod 600 "$CONFIG_DIR/env"
        warn "Created $CONFIG_DIR/env - you must edit this file with your settings"
    else
        info "Config file already exists, not overwriting"
    fi
}

install_systemd() {
    info "Installing systemd units..."

    cp "$SCRIPT_DIR/systemd/traefik-cloudflare-sync.service" "$SYSTEMD_DIR/"
    cp "$SCRIPT_DIR/systemd/traefik-cloudflare-sync.path" "$SYSTEMD_DIR/"
    cp "$SCRIPT_DIR/systemd/traefik-cloudflare-sync.timer" "$SYSTEMD_DIR/"

    systemctl daemon-reload

    info "Systemd units installed"
}

enable_service() {
    local mode="${1:-path}"

    case "$mode" in
        path)
            info "Enabling path-based activation (sync on config change)..."
            systemctl enable traefik-cloudflare-sync.path
            systemctl start traefik-cloudflare-sync.path
            ;;
        timer)
            info "Enabling timer-based activation (sync every 5 minutes)..."
            systemctl enable traefik-cloudflare-sync.timer
            systemctl start traefik-cloudflare-sync.timer
            ;;
        both)
            info "Enabling both path and timer activation..."
            systemctl enable traefik-cloudflare-sync.path traefik-cloudflare-sync.timer
            systemctl start traefik-cloudflare-sync.path traefik-cloudflare-sync.timer
            ;;
        none)
            info "Skipping service activation"
            ;;
        *)
            error "Unknown mode: $mode"
            exit 1
            ;;
    esac
}

print_usage() {
    cat <<EOF
Usage: $0 [OPTIONS]

Install traefik-cloudflare-sync and configure systemd services.

Options:
    -m, --mode MODE     Activation mode: path, timer, both, none (default: path)
    -h, --help          Show this help message

After installation:
    1. Edit /etc/traefik-cloudflare-sync/env with your settings
    2. Test with: traefik-cloudflare-sync sync /etc/traefik/conf.d/ --zone YOUR_ZONE --dry-run
    3. Run manually once: systemctl start traefik-cloudflare-sync.service

EOF
}

main() {
    local mode="path"

    while [[ $# -gt 0 ]]; do
        case "$1" in
            -m|--mode)
                mode="$2"
                shift 2
                ;;
            -h|--help)
                print_usage
                exit 0
                ;;
            *)
                error "Unknown option: $1"
                print_usage
                exit 1
                ;;
        esac
    done

    check_root
    check_dependencies
    install_uv

    info "Installing traefik-cloudflare-sync..."
    echo

    install_package
    install_config
    install_systemd
    enable_service "$mode"

    echo
    info "Installation complete!"
    echo
    echo "Next steps:"
    echo "  1. Edit /etc/traefik-cloudflare-sync/env with your Cloudflare API token and zone"
    echo "  2. Test: traefik-cloudflare-sync sync /etc/traefik/conf.d/ --zone YOUR_ZONE --dry-run"
    echo "  3. Run once: systemctl start traefik-cloudflare-sync.service"
    echo
}

main "$@"
