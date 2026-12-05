# Collect the data from the collectors and then set the data to the prometheus format

import re
import psutil

from prometheus_client import Gauge
from prometheus_client import Counter
from prometheus_client import generate_latest

from collectors.system_metrics.network import get_network_stats_snapshot
from collectors.system_metrics.packet_loss import collect_packet_loss

_previous_network_io = None
_previous_network_io_per_interface = {}

# Network IO system_metrics
network_byte_sent = Counter(
    "network_byte_sent_total",
    "Total bytes sent through network interfaces"
)

network_byte_received = Counter(
    "network_byte_received_total",
    "Total bytes received through network interfaces"
)

network_packets_sent = Counter(
    "network_packets_sent_total",
    "Total packets sent through network interfaces"
)

network_packets_received = Counter(
    "network_packets_received_total",
    "Total packets received through network interfaces"
)

# Per-interface Network IO Metrics

network_interface_bytes_sent = Counter(
    "network_interface_bytes_sent_total",
    "Total bytes sent through network interfaces",
    ["interface"]
)

network_interface_bytes_received = Counter(
    "network_interface_bytes_received_total",
    "Total bytes received through network interfaces",
    ["interface"]
)

network_interface_drops_in = Counter(
    "network_interface_drops_in_total",
    "Total incoming packet drops for each network interface",
    ["interface"]
)

# Network errors and drops
network_errors_in = Counter(
    "network_errors_in_total",
    "Total incoming network errors"
)

network_errors_out = Counter(
    "network_errors_out_total",
    "Total outgoing network errors"
)

network_drops_in = Counter(
    "network_drops_in_total",
    "Total incoming network packet drops"
)

network_drops_out = Counter(
    "network_drops_out_total",
    "Total outgoing network packet drops"
)

# Interface system_metrics
network_interface_up = Gauge(
    "network_interface_up",
    "Network interface status",
    ["interface"]
)

network_interface_speed = Gauge(
    "network_interface_speed_mbps",
    "Network interface speed in Mbps",
    ["interface"]
)

network_interface_mtu = Gauge(
    "network_interface_mtu",
    "Maximum transmission unit size",
    ["interface"]
)

# Connection/process system_metrics
network_active_connections = Gauge(
    "network_active_connections",
    "Number of active network send_decisions"
)

network_processes = Gauge(
    "network_processes_using_network",
    "Number of processes using network send_decisions"
)

network_connection_info = Gauge(
    "network_connection_info",
    "Active network connection information",
    [
        "connection",
        "port",
        "ip",
        "state",
        "process"
    ]
)

network_process_rate = Gauge(
    "network_process_network_rate_bytes_per_second",
    "Network traffic rate per process",
    [
        "process"
    ]
)


# --------------------------------------------------
# NETWORK PACKET LOSS METRICS
# --------------------------------------------------

network_packet_loss_percent = Gauge(
    "network_packet_loss_percent",
    "Percentage of ICMP packets lost",
    ["target", "target_type"]
)

network_ping_packets_sent = Gauge(
    "network_ping_packets_sent",
    "Number of packets sent in the latest ICMP test",
    ["target", "target_type"]
)

network_ping_packets_received = Gauge(
    "network_ping_packets_received",
    "Number of packets received in the latest ICMP test",
    ["target", "target_type"]
)

network_ping_rtt_min_ms = Gauge(
    "network_ping_rtt_min_ms",
    "Minimum ICMP round-trip time in milliseconds",
    ["target", "target_type"]
)

network_ping_rtt_average_ms = Gauge(
    "network_ping_rtt_average_ms",
    "Average ICMP round-trip time in milliseconds",
    ["target", "target_type"]
)

network_ping_rtt_max_ms = Gauge(
    "network_ping_rtt_max_ms",
    "Maximum ICMP round-trip time in milliseconds",
    ["target", "target_type"]
)

network_ping_rtt_mdev_ms = Gauge(
    "network_ping_rtt_mdev_ms",
    "ICMP round-trip time mean deviation in milliseconds",
    ["target", "target_type"]
)

network_ping_probe_completed = Gauge(
    "network_ping_probe_completed",
    "Whether the latest ICMP measurement completed successfully",
    ["target", "target_type"]
)


# --------------------------------------------------
# PACKET LOSS METRIC COLLECTION
# --------------------------------------------------

def update_packet_loss_metrics():

    results = collect_packet_loss()

    measurement_metrics = [
        (network_packet_loss_percent, "packet_loss_percent"),
        (network_ping_packets_sent, "packets_sent"),
        (network_ping_packets_received, "packets_received"),
        (network_ping_rtt_min_ms, "rtt_min_ms"),
        (network_ping_rtt_average_ms, "rtt_avg_ms"),
        (network_ping_rtt_max_ms, "rtt_max_ms"),
        (network_ping_rtt_mdev_ms, "rtt_mdev_ms")
    ]

    for result in results:

        target = result.get("target")
        target_type = result.get("target_type")

        if not target or not target_type:
            continue

        labels = {
            "target": target,
            "target_type": target_type
        }

        label_values = (target, target_type)

        probe_completed = result.get(
            "probe_completed",
            False
        )

        network_ping_probe_completed.labels(
            **labels
        ).set(int(probe_completed))

        # If the probe failed, remove old measurements.
        # This prevents displaying stale values as current data.
        if not probe_completed:

            for metric, _ in measurement_metrics:
                metric.remove(*label_values)

            continue

        # Update the latest successful measurements.
        for metric, result_key in measurement_metrics:

            value = result.get(result_key)

            if value is None:
                # RTT values may be unavailable when
                # every packet is lost.
                metric.remove(*label_values)

            else:
                metric.labels(**labels).set(value)


def parse_address(address):

    if not address or address == "()":
        return "unknown", "unknown"

    ip_match = re.search(
        r"ip='([^']+)'",
        address
    )

    port_match = re.search(
        r"port=(\d+)",
        address
    )

    ip = ip_match.group(1) if ip_match else "unknown"

    port = port_match.group(1) if port_match else "unknown"

    return ip, port

def calculate_counter_increment(current, previous):
    if current >= previous:
        return current - previous

    # Handle a counter reset, such as an interface restarting.
    return current

def update_network_metrics():

    global _previous_network_io

    network = get_network_stats_snapshot()

    current_io = network["network_io"]

    # Per-interface network metrics

    current_interface_io = network.get(
        "network_io_per_interface",
        {}
    )

    for interface, current in current_interface_io.items():

        sent_counter = network_interface_bytes_sent.labels(
            interface = interface
        )

        received_counter = network_interface_bytes_received.labels(
            interface = interface
        )

        drops_counter = network_interface_drops_in.labels(
            interface=interface
        )

        previous = _previous_network_io_per_interface.get(interface)

        if previous is not None:

            sent_counter.inc(
                calculate_counter_increment(
                    current["bytes_sent"],
                    previous["bytes_sent"]
                )
            )

            received_counter.inc(
                calculate_counter_increment(
                    current["bytes_received"],
                    previous["bytes_received"]
                )
            )

            drops_counter.inc(
                calculate_counter_increment(
                    current["drops_in"],
                    previous["drops_in"]
                )
            )

        _previous_network_io_per_interface[interface] = current.copy()

    if _previous_network_io is None:
        _previous_network_io = current_io.copy()

    else:
        network_byte_sent.inc(
            max(
                0,
                current_io["bytes_sent"] -
                _previous_network_io["bytes_sent"]
            )
        )

        network_byte_received.inc(
            max(
                0,
                current_io["bytes_received"] -
                _previous_network_io["bytes_received"]
            )
        )

        network_packets_sent.inc(
            max(
                0,
                current_io["packets_sent"] -
                _previous_network_io["packets_sent"]
            )
        )

        network_packets_received.inc(
            max(
                0,
                current_io["packets_received"] -
                _previous_network_io["packets_received"]
            )
        )

        network_errors_in.inc(
            max(
                0,
                current_io["errors_in"] -
                _previous_network_io["errors_in"]
            )
        )

        network_errors_out.inc(
            max(
                0,
                current_io["errors_out"] -
                _previous_network_io["errors_out"]
            )
        )

        network_drops_in.inc(
            max(
                0,
                current_io["drops_in"] -
                _previous_network_io["drops_in"]
            )
        )

        network_drops_out.inc(
            max(
                0,
                current_io["drops_out"] -
                _previous_network_io["drops_out"]
            )
        )

        _previous_network_io = current_io.copy()

    for interface, data in network["interfaces"].items():
        network_interface_up.labels(
            interface=interface
        ).set(
            int(data["is_up"])
        )

        network_interface_speed.labels(
            interface=interface
        ).set(
            data["speed_mbps"]
        )

        network_interface_mtu.labels(
            interface=interface
        ).set(
            data["mtu"]
        )

    # Connections
    connections = network["send_decisions"]

    network_active_connections.set(
        len(connections)
    )

    network_connection_info.clear()

    for conn in connections:

        if conn["status"] != "ESTABLISHED":
            continue

        remote_ip, remote_port = parse_address(
            conn["remote_address"]
        )

        try:
            process_bytes = 0

            if conn["pid"]:
                process = psutil.Process(
                    conn["pid"]
                )

                process_name = process.name()

                io = process.io_counters()

                process_bytes = (
                        io.read_bytes +
                        io.write_bytes
                )

            else:
                process_name = "unknown"

        except Exception:
            process_name = "unknown"
            process_bytes = 0

        connection_id = (
            f"{remote_ip}:{remote_port}:{process_name}"
        )

        network_connection_info.labels(
            connection=connection_id,
            port=remote_port,
            ip=remote_ip,
            state=conn["status"],
            process=process_name
        ).set(1)

        network_process_rate.labels(
            process=process_name
        ).set(process_bytes)

    # Processes
    network_processes.set(
        len(network["network_processes"])
    )

    return generate_latest().decode("utf-8")

if __name__ == "__main__":

    update_network_metrics()
    metrics = generate_latest()
    print(metrics.decode("utf-8"))