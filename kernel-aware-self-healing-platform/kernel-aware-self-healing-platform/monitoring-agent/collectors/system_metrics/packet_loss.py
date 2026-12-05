import logging
import os
import re
import subprocess

logger = logging.getLogger(__name__)

# Monitoring configuration
PACKET_COUNT = 10
REPLY_TIMEOUT = 1

EXTERNAL_TARGETS = [
    "1.1.1.1"
]

# Extract packet statistics from Linux ping output
PACKET_STATS_PATTERN = re.compile(
    r"(\d+)\s+packets transmitted,\s*"
    r"(\d+)\s+(?:packets\s+)?received,\s*"
    r"([\d.]+)%\s*packet loss",
    re.IGNORECASE
)

# Extract round-trip time statistics
RTT_STATS_PATTERN = re.compile(
    r"(?:rtt|round-trip).*?=\s*"
    r"([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+)\s*ms",
    re.IGNORECASE
)


def get_default_gateway():
    """
    Dynamically discover the IPv4 default gateway.
    """

    try:
        result = subprocess.run(
            ["ip", "-4", "route", "show", "default"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            env={**os.environ, "LC_ALL": "C"}
        )

        if result.returncode != 0:
            logger.error("Unable to retrieve default gateway")
            return None

        for line in result.stdout.splitlines():
            fields = line.split()

            if "via" in fields:
                gateway_index = fields.index("via") + 1

                if gateway_index < len(fields):
                    return fields[gateway_index]

        logger.warning("No IPv4 default gateway found")
        return None

    except (OSError, subprocess.TimeoutExpired) as error:
        logger.error("Gateway discovery failed: %s", error)
        return None


def ping_target(target, target_type,
                count=PACKET_COUNT,
                reply_timeout=REPLY_TIMEOUT):
    """
    Send ICMP packets and calculate packet loss and RTT.
    """

    if count <= 0 or reply_timeout <= 0:
        raise ValueError("Count and reply timeout must be positive")

    command = [
        "ping",
        "-n",
        "-c", str(count),
        "-W", str(reply_timeout),
        target
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=(count * reply_timeout) + 5,
            check=False,
            env={**os.environ, "LC_ALL": "C"}
        )

        output = result.stdout + "\n" + result.stderr

        packet_match = PACKET_STATS_PATTERN.search(output)

        if not packet_match:
            logger.warning(
                "Could not extract ping statistics for %s: %s",
                target,
                output.strip()
            )

            return {
                "target": target,
                "target_type": target_type,
                "probe_completed": False,
                "error": "Could not extract ping statistics"
            }

        packets_sent = int(packet_match.group(1))
        packets_received = int(packet_match.group(2))

        packets_lost = max(
            packets_sent - packets_received, 0
        )

        packet_loss_percent = (
            (packets_lost / packets_sent) * 100
            if packets_sent > 0 else None
        )

        # RTT values may not exist when no replies are received.
        rtt_match = RTT_STATS_PATTERN.search(output)

        if rtt_match:
            rtt_min = float(rtt_match.group(1))
            rtt_avg = float(rtt_match.group(2))
            rtt_max = float(rtt_match.group(3))
            rtt_mdev = float(rtt_match.group(4))
        else:
            rtt_min = None
            rtt_avg = None
            rtt_max = None
            rtt_mdev = None

        return {
            "target": target,
            "target_type": target_type,
            "probe_completed": True,
            "packets_sent": packets_sent,
            "packets_received": packets_received,
            "packets_lost": packets_lost,
            "packet_loss_percent": (
                round(packet_loss_percent, 2)
                if packet_loss_percent is not None else None
            ),
            "rtt_min_ms": rtt_min,
            "rtt_avg_ms": rtt_avg,
            "rtt_max_ms": rtt_max,
            "rtt_mdev_ms": rtt_mdev
        }

    except FileNotFoundError:
        logger.error("The ping command is not installed")

    except subprocess.TimeoutExpired:
        logger.error("Ping operation timed out for %s", target)

    except OSError as error:
        logger.error("Ping failed for %s: %s", target, error)

    return {
        "target": target,
        "target_type": target_type,
        "probe_completed": False,
        "error": "Ping operation failed"
    }


def collect_packet_loss():
    """
    Collect packet-loss information for the gateway
    and configured external destinations.
    """

    results = []

    # Discover gateway dynamically
    gateway = get_default_gateway()

    if gateway:
        gateway_result = ping_target(
            target=gateway,
            target_type="gateway"
        )
        results.append(gateway_result)

    # Monitor configured external destinations
    for target in EXTERNAL_TARGETS:
        external_result = ping_target(
            target=target,
            target_type="external"
        )
        results.append(external_result)

    return results


# Run independently for testing
if __name__ == "__main__":

    from pprint import pprint

    print("=== Packet Loss Monitoring Test ===")

    packet_loss_results = collect_packet_loss()

    pprint(packet_loss_results)
