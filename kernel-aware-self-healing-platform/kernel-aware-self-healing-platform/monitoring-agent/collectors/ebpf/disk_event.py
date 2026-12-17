"""Disk, block-device, and filesystem event vocabulary."""

DISK_EVENT_TYPES = frozenset({
    "DISK_READ",
    "DISK_WRITE",
    "IO_LATENCY",
    "IO_ERROR",
    "BLOCK_REQUEST",
    "FILE_OPEN",
    "FILE_CLOSE",
    "FILE_CREATE",
    "FILE_DELETE",
    "FILE_MODIFY",
    "DIRECTORY_OPERATION",
    "FILE_PERMISSION_CHANGE",
    "FILE_ACCESS_FAILURE",
})
