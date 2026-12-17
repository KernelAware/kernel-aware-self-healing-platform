"""Kernel-internal event vocabulary for future tracepoint/kprobe collectors."""

KERNEL_EVENT_TYPES = frozenset({
    "KERNEL_FUNCTION_CALL",
    "KERNEL_ERROR",
    "KERNEL_WARNING",
    "KERNEL_PANIC",
    "KERNEL_MODULE",
    "SYSTEM_CALL",
    "LOCK_CONTENTION",
    "KERNEL_SCHEDULING",
    "KERNEL_INTERRUPT",
    "KERNEL_MEMORY_ALLOCATION",
})
