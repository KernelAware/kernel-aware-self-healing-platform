"""CPU-related eBPF event identifiers and their public event names."""

# These IDs are written into the BPF perf-event payload by ebpf_manager.py.
# Keep them in one module so the BPF producer and Python decoder use the same
# contract.
CPU_EVENT_TYPE_NAMES = {
    13: "CPU_UTILIZATION",
    14: "CPU_MIGRATION",
    15: "RUN_QUEUE_LATENCY",
    16: "CPU_TIME_PER_PROCESS",
    17: "CPU_THROTTLING",
    18: "INTERRUPT",
    19: "SOFTIRQ",
}

CPU_EVENT_TYPES = frozenset(CPU_EVENT_TYPE_NAMES.values())
