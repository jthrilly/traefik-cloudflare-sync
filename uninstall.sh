#!/usr/bin/env bash
set -euo pipefail

# traefik-cloudflare-sync uninstallation script

CONFIG_DIR="/etc/traefik-cloudflare-sync"
SYSTEMD_DIR="/etc/systemd/system"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

info() { echo -e "${GREEN}[INFO]${NC} $*"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*" >&2; }

check_root() {
    if [[ $EUID -ne 0 ]]; then
        error "This script must be run as root (or with sudo)"
        exit 1
    fi
}

stop_services() {
    info "Stopping services..."
    
    systemctl stop traefik-cloudflare-sync.path 2>/dev/null || true
    systemctl stop traefik-cloudflare-sync.timer 2>/dev/null || true
    systemctl stop traefik-cloudflare-sync.service 2>/dev/null || true
    
    systemctl disable traefik-cloudflare-sync.path 2>/dev/null || true
    systemctl disable traefik-cloudflare-sync.timer 2>/dev/null || true
}

remove_systemd() {
    info "Removing systemd units..."
    
    rm -f "$SYSTEMD_DIR/traefik-cloudflare-sync.service"
    rm -f "$SYSTEMD_DIR/traefik-cloudflare-sync.path"
    rm -f "$SYSTEMD_DIR/traefik-cloudflare-sync.timer"
    
    systemctl daemon-reload
}

remove_package() {
    info "Removing Python package..."
    
    local pip_cmd="pip3"
    if ! command -v pip3 &> /dev/null; then
        pip_cmd="pip"
    fi
    
    $pip_cmd uninstall -y traefik-cloudflare-sync 2>/dev/null || \
        warn "Package may not have been installed via pip"
    
    # Remove any symlinks we created
    rm -f /usr/local/bin/traefik-cloudflare-sync
}

remove_config() {
    if [[ -d "$CONFIG_DIR" ]]; then
        warn "Config directory $CONFIG_DIR still exists"
        read -p "Remove configuration? (y/N) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            rm -rf "$CONFIG_DIR"
            info "Removed $CONFIG_DIR"
        else
            info "Kept $CONFIG_DIR"
        fi
    fi
}

main() {
    check_root
    
    info "Uninstalling traefik-cloudflare-sync..."
    echo
    
    stop_services
    remove_systemd
    remove_package
    remove_config
    
    echo
    info "Uninstallation complete"
}

main "$@"
