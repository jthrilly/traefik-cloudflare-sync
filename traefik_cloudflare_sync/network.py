"""Network utilities for detecting local IP addresses."""

import socket
import subprocess


def get_default_lan_ip() -> str | None:
    """
    Detect the default LAN IP address.

    Uses a UDP socket connection trick to determine which interface
    would be used to reach external addresses, then returns that IP
    if it's in a private range.
    """
    try:
        # Create a UDP socket and "connect" to an external address
        # This doesn't send any data, just determines routing
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("1.1.1.1", 53))
            ip = s.getsockname()[0]

        # Verify it's a private IP
        if is_private_ip(ip):
            return ip
        return None
    except OSError:
        return None


def get_interface_ip(interface: str) -> str | None:
    """
    Get the IPv4 address of a specific network interface.

    Args:
        interface: Interface name (e.g., 'eth0', 'enp0s3', 'en0')

    Returns:
        IP address string or None if not found
    """
    try:
        # Try using 'ip' command (Linux)
        result = subprocess.run(
            ["ip", "-4", "addr", "show", interface],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            for line in result.stdout.split("\n"):
                line = line.strip()
                if line.startswith("inet "):
                    # Format: inet 192.168.1.100/24 ...
                    ip = line.split()[1].split("/")[0]
                    return ip
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass

    try:
        # Fallback: try 'ifconfig' (macOS, older Linux)
        result = subprocess.run(
            ["ifconfig", interface],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            for line in result.stdout.split("\n"):
                line = line.strip()
                if "inet " in line and "inet6" not in line:
                    # Format varies: "inet 192.168.1.100 ..." or "inet addr:192.168.1.100 ..."
                    parts = line.split()
                    for i, part in enumerate(parts):
                        if part == "inet" and i + 1 < len(parts):
                            ip = parts[i + 1].replace("addr:", "")
                            return ip
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass

    return None


def is_private_ip(ip: str) -> bool:
    """Check if an IP address is in a private range (RFC 1918)."""
    parts = ip.split(".")
    if len(parts) != 4:
        return False

    try:
        octets = [int(p) for p in parts]
    except ValueError:
        return False

    # 10.0.0.0/8
    if octets[0] == 10:
        return True

    # 172.16.0.0/12
    if octets[0] == 172 and 16 <= octets[1] <= 31:
        return True

    # 192.168.0.0/16
    if octets[0] == 192 and octets[1] == 168:
        return True

    return False


def detect_lan_ip(interface: str | None = None) -> str | None:
    """
    Detect LAN IP address, optionally from a specific interface.

    Args:
        interface: Optional interface name to use

    Returns:
        IP address string or None if detection failed
    """
    if interface:
        return get_interface_ip(interface)
    return get_default_lan_ip()
