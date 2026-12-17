"""Network-related events that can be emitted by eBPF network collectors."""

NETWORK_EVENT_TYPES = frozenset({
    "TCP_CONNECT",
    "TCP_CLOSE",
    "TCP_RETRANSMIT",
    "TCP_RESET",
    "UDP_TRAFFIC",
    "PACKET_DROP",
    "PACKET_ERROR",
    "NETWORK_LATENCY",
    "BANDWIDTH",
    "DNS_ACTIVITY",
    "SOCKET_EVENT",
    "NETWORK_INTERFACE",
})
