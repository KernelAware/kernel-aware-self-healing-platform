from .cpu_events import CPU_EVENT_TYPE_NAMES
from .advanced_events import ADVANCED_EVENT_TYPES
from .container_events import CONTAINER_EVENT_TYPES
from .disk_event import DISK_EVENT_TYPES
from .kernel_events import KERNEL_EVENT_TYPES
from .memory_events import MEMORY_EVENT_TYPES
from .network_events import NETWORK_EVENT_TYPES
from .security_events import SECURITY_EVENT_TYPES


EVENT_TYPE_NAMES = {
    1: "PROCESS_START", 2: "PROCESS_EXIT", 3: "PROCESS_EXEC", 4: "OOM_KILL",
    5: "TCP_CONNECT", 6: "TCP_CLOSE", 7: "TCP_RETRANSMIT", 8: "TCP_RESET",
    9: "SCHED_SWITCH", 10: "PAGE_FAULT", 11: "BLOCK_IO", 12: "SIGNAL_SEND",
    **CPU_EVENT_TYPE_NAMES,
}

# Complete category vocabulary used by collectors and API validation. The
# numeric mapping above remains limited to events currently emitted by the BPF
# program, preserving compatibility with the existing perf-event payload.
COLLECTOR_EVENT_TYPES = (
    frozenset(EVENT_TYPE_NAMES.values())
    | MEMORY_EVENT_TYPES
    | DISK_EVENT_TYPES
    | NETWORK_EVENT_TYPES
    | KERNEL_EVENT_TYPES
    | SECURITY_EVENT_TYPES
    | CONTAINER_EVENT_TYPES
    | ADVANCED_EVENT_TYPES
)
