"""Parse Traefik dynamic configuration files."""

import re
from pathlib import Path

import yaml

from .models import TraefikRouter


def parse_host_rule(rule: str) -> list[str]:
    """
    Extract hostnames from a Traefik router rule.

    Handles:
    - Host(`example.com`)
    - Host(`a.com`) || Host(`b.com`)
    - Host(`a.com`, `b.com`)
    """
    # Match Host() or Host`` patterns with backtick-delimited hostnames
    host_pattern = r"Host\s*\(\s*`([^`]+)`(?:\s*,\s*`([^`]+)`)*\s*\)"
    hostnames: list[str] = []

    for match in re.finditer(host_pattern, rule):
        # Group 1 is always the first hostname
        hostnames.append(match.group(1))
        # Additional hostnames in the same Host() call
        # We need to re-parse the full match to get all backtick-delimited values
        full_match = match.group(0)
        all_hosts = re.findall(r"`([^`]+)`", full_match)
        for host in all_hosts:
            if host not in hostnames:
                hostnames.append(host)

    return hostnames


def parse_traefik_config(config_path: Path) -> list[TraefikRouter]:
    """
    Parse a Traefik dynamic configuration file and extract router information.

    Args:
        config_path: Path to a YAML configuration file or directory

    Returns:
        List of TraefikRouter objects
    """
    routers: list[TraefikRouter] = []

    if config_path.is_dir():
        # Parse all YAML files in directory
        for yaml_file in config_path.glob("*.yml"):
            routers.extend(_parse_single_file(yaml_file))
        for yaml_file in config_path.glob("*.yaml"):
            routers.extend(_parse_single_file(yaml_file))
    else:
        routers.extend(_parse_single_file(config_path))

    return routers


def _parse_single_file(file_path: Path) -> list[TraefikRouter]:
    """Parse a single YAML configuration file."""
    routers: list[TraefikRouter] = []

    with open(file_path) as f:
        config = yaml.safe_load(f)

    if not config:
        return routers

    http_config = config.get("http", {})
    router_configs = http_config.get("routers", {})

    for router_name, router_config in router_configs.items():
        if not isinstance(router_config, dict):
            continue

        rule = router_config.get("rule", "")
        hostnames = parse_host_rule(rule)

        if not hostnames:
            continue

        middlewares = router_config.get("middlewares", [])
        if middlewares is None:
            middlewares = []

        priority = router_config.get("priority", 0)

        routers.append(
            TraefikRouter(
                name=router_name,
                hostnames=hostnames,
                middlewares=middlewares,
                priority=priority,
            )
        )

    return routers


def get_local_only_hostnames(
    config_path: Path,
    middleware_name: str = "local-only",
) -> list[str]:
    """
    Get all hostnames from routers that use the specified middleware.

    Args:
        config_path: Path to Traefik configuration file or directory
        middleware_name: Name of the middleware to filter by

    Returns:
        List of hostnames that should have local-only DNS records
    """
    routers = parse_traefik_config(config_path)
    hostnames: list[str] = []

    for router in routers:
        if router.uses_middleware(middleware_name):
            hostnames.extend(router.hostnames)

    return list(set(hostnames))  # Deduplicate
