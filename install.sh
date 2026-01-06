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
    local missing=()
    
    if ! command -v python3 &> /dev/null; then
        missing+=("python3")
    fi
    
    if ! command -v pip3 &> /dev/null && ! command -v pip &> /dev/null; then
        missing+=("pip")
    fi
    
    if [[ ${#missing[@]} -gt 0 ]]; then
        error "Missing dependencies: ${missing[*]}"
        exit 1
    fi
}

install_package() {
    info "Installing Python package..."
    
    # Prefer pip3, fall back to pip
    local pip_cmd="pip3"
    if ! command -v pip3 &> /dev/null; then
        pip_cmd="pip"
    fi
    
    # Install to system
    $pip_cmd install --break-system-packages "$SCRIPT_DIR" || \
        $pip_cmd install "$SCRIPT_DIR"
    
    # Verify installation
    if command -v traefik-cloudflare-sync &> /dev/null; then
        info "Package installed successfully"
    else
        # Try to find where it was installed and symlink
        local bin_path
        bin_path=$(python3 -c "import site; print(site.USER_BASE)")/bin/traefik-cloudflare-sync
        if [[ -f "$bin_path" ]]; then
            ln -sf "$bin_path" "${INSTALL_PREFIX}/bin/traefik-cloudflare-sync"
            info "Created symlink to ${INSTALL_PREFIX}/bin/traefik-cloudflare-sync"
        else
            warn "Could not find installed binary, you may need to add it to PATH"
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
