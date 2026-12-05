import logging
import socket
from pathlib import Path

import psutil

logger = logging.getLogger(__name__)


def _get_interface_type(interface_name: str) -> str:
    """
    Identify the interface type using Linux sysfs information.
    """

    interface_path = Path("/sys/class/net") / interface_name

    if (interface_path / "wireless").exists():
        return "Wi-Fi"

    if (interface_path / "bridge").exists():
        return "Bridge"

    if (interface_path / "tun_flags").exists():
        return "Virtual"

    if (interface_path / "device").exists():
        return "Ethernet"

    return "Other"


def get_network_interface_inventory() -> list[dict]:
    """
    Discover network interfaces and collect their inventory details.

    Excludes the loopback interface but includes interfaces
    that are currently DOWN.
    """

    try:
        interface_stats = psutil.net_if_stats()
        interface_addresses = psutil.net_if_addrs()

        interface_names = sorted(
            set(interface_stats) | set(interface_addresses)
        )

        inventory = []

        for interface_name in interface_names:

            if interface_name == "lo":
                continue

            stats = interface_stats.get(interface_name)
            addresses = interface_addresses.get(interface_name, [])

            mac_address = None
            ipv4_address = None
            ipv6_address = None

            for address in addresses:

                if address.family in {
                    getattr(psutil, "AF_LINK", None),
                    getattr(socket, "AF_PACKET", None),
                }:
                    if address.address and ":" in address.address:
                        mac_address = address.address

                elif address.family == socket.AF_INET:
                    if address.address != "127.0.0.1":
                        ipv4_address = address.address

                elif address.family == socket.AF_INET6:
                    candidate = address.address.split("%")[0]

                    if candidate != "::1":
                        ipv6_address = candidate

            # Prefer IPv4 when available; otherwise use IPv6.
            ip_address = ipv4_address or ipv6_address

            operational_status = (
                "UP" if stats and stats.isup else
                "DOWN" if stats else
                "UNKNOWN"
            )

            inventory.append({
                "interface_name": interface_name,
                "interface_type": _get_interface_type(interface_name),
                "mac_address": mac_address,
                "ip_address": ip_address,
                "operational_status": operational_status,
            })

        return inventory

    except Exception:
        logger.exception(
            "Network interface inventory discovery failed"
        )
        raise


if __name__ == "__main__":
    interfaces = get_network_interface_inventory()

    print("=== Network Interface Inventory ===")

    for interface in interfaces:
        print(interface)
