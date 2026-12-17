"""Memory-related events that can be emitted by eBPF memory collectors."""

MEMORY_EVENT_TYPES = frozenset({
    "MEMORY_ALLOCATION",
    "MEMORY_DEALLOCATION",
    "PAGE_FAULT",
    "PAGE_ALLOCATION",
    "PAGE_RECLAIM",
    "MEMORY_PRESSURE",
    "OOM_KILL",
    "SWAP_ACTIVITY",
    "SLAB_ALLOCATION",
    "MEMORY_MAPPING",
})
