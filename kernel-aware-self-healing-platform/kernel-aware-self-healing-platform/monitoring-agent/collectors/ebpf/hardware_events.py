"""Hardware tracepoints: temperature, cooling, fan speed, and NVMe notices.

They run in a separate BPF program from the other events, so a kernel without
one of them, or a failure to load them, does not affect the main collector.
These events describe the machine, not the task that happened to be running,
so they carry no PID or process name.
"""

import re

# Tracepoint -> BPF source. Only those the running kernel has are loaded.
_PROBES = {
    ("thermal", "thermal_temperature"): r"""
TRACEPOINT_PROBE(thermal, thermal_temperature) {
    struct hardware_event_t event = {};
    event.event_type = 1;
    event.id = args->id;
    event.value = args->temp;
    event.previous = args->temp_prev;
    TP_DATA_LOC_READ_STR(&event.label, thermal_zone, sizeof(event.label));
    return submit(args, &event);
}
""",
    ("thermal", "thermal_zone_trip"): r"""
TRACEPOINT_PROBE(thermal, thermal_zone_trip) {
    struct hardware_event_t event = {};
    event.event_type = 2;
    event.id = args->id;
    event.value = args->trip;
    event.previous = args->trip_type;
    TP_DATA_LOC_READ_STR(&event.label, thermal_zone, sizeof(event.label));
    return submit(args, &event);
}
""",
    ("thermal", "cdev_update"): r"""
TRACEPOINT_PROBE(thermal, cdev_update) {
    struct hardware_event_t event = {};
    event.event_type = 3;
    event.value = args->target;
    TP_DATA_LOC_READ_STR(&event.label, type, sizeof(event.label));
    return submit(args, &event);
}
""",
    ("nvme", "nvme_async_event"): r"""
TRACEPOINT_PROBE(nvme, nvme_async_event) {
    struct hardware_event_t event = {};
    event.event_type = 4;
    event.id = args->ctrl_id;
    event.value = args->result;
    return submit(args, &event);
}
""",
    # Fires when a program reads a sensor file. The agent's own health
    # collector reads the fans every minute, so there is always a reading.
    ("hwmon", "hwmon_attr_show"): r"""
TRACEPOINT_PROBE(hwmon, hwmon_attr_show) {
    struct hardware_event_t event = {};
    event.event_type = 5;
    event.id = args->index;
    event.value = args->val;
    TP_DATA_LOC_READ_STR(&event.label, attr_name, sizeof(event.label));
    /* Skip other sensors, and unused fan connectors, which read 0. */
    if (event.label[0] != 'f' || event.label[1] != 'a' ||
        event.label[2] != 'n' || event.value <= 0) {
        return 0;
    }
    return submit(args, &event);
}
""",
}

_HEADER = r"""
#include <uapi/linux/ptrace.h>
#include <uapi/linux/thermal.h>

struct hardware_event_t {
    u64 timestamp_ns;
    s64 value;
    s64 previous;
    u32 event_type;
    s32 id;
    char label[32];
};

BPF_PERF_OUTPUT(hardware_events);

static __always_inline int submit(void *ctx, struct hardware_event_t *event) {
    event->timestamp_ns = bpf_ktime_get_ns();
    hardware_events.perf_submit(ctx, event, sizeof(*event));
    return 0;
}
"""

# enum thermal_trip_type
_TRIP_TYPES = {0: "active", 1: "passive", 2: "hot", 3: "critical"}
_TRIP_SEVERITIES = {"hot": "error", "critical": "critical"}

# NVMe Base Specification, Asynchronous Event Request, completion dword 0.
_NVME_TYPES = {
    0: "error", 1: "smart_health", 2: "notice", 6: "io_command_set", 7: "vendor_specific",
}
_NVME_SMART_INFO = {
    0: "reliability_degraded", 1: "temperature_threshold", 2: "spare_below_threshold",
}


def build_program(tracepoint_exists):
    """Return (BPF source or None, names of the tracepoints this kernel lacks)."""
    present = [key for key in _PROBES if tracepoint_exists(*key)]
    missing = [":".join(key) for key in _PROBES if key not in present]
    source = _HEADER + "".join(_PROBES[key] for key in present) if present else None
    return source, missing


def _celsius(millidegrees):
    # The kernel uses -274000 (below absolute zero) for "no reading".
    return None if millidegrees <= -273_150 else millidegrees / 1000


def decode_hardware_event(raw):
    """Turn a raw perf record into event_from_bcc() input, or None if unknown."""
    kind, number, value = int(raw.event_type), int(raw.id), int(raw.value)
    label = bytes(raw.label).split(b"\0", 1)[0].decode(errors="replace") or None
    severity = "info"

    if kind == 1:
        event_type, device = "THERMAL_TEMPERATURE", label
        details = {
            "thermal_zone": label, "zone_id": number,
            "temperature_celsius": _celsius(value),
            "previous_celsius": _celsius(int(raw.previous)),
            "source": "thermal:thermal_temperature",
        }
    elif kind == 2:
        event_type, device = "THERMAL_ZONE_TRIP", label
        trip_type = _TRIP_TYPES.get(int(raw.previous), "unknown")
        severity = _TRIP_SEVERITIES.get(trip_type, "warning")
        details = {
            "thermal_zone": label, "zone_id": number,
            "trip_id": value, "trip_type": trip_type,
            "source": "thermal:thermal_zone_trip",
        }
    elif kind == 3:
        event_type, device = "COOLING_DEVICE_UPDATE", label
        details = {
            "cooling_device": label, "cooling_level": value,
            "source": "thermal:cdev_update",
        }
    elif kind == 4:
        event_type, device = "NVME_ASYNC_EVENT", f"nvme{number}"
        notice, info = value & 0x7, (value >> 8) & 0xFF
        notice_type = _NVME_TYPES.get(notice, "unknown")
        severity = {"error": "error", "smart_health": "warning"}.get(notice_type, "info")
        details = {
            "controller": device, "notice_type": notice_type, "notice_info": info,
            "log_page": (value >> 16) & 0xFF, "result": value,
            "source": "nvme:nvme_async_event",
        }
        if notice_type == "smart_health" and info in _NVME_SMART_INFO:
            details["health_issue"] = _NVME_SMART_INFO[info]
    elif kind == 5:
        # "fan1_input" is the speed; fan1_max, fan1_target, etc. are settings.
        fan = re.fullmatch(r"fan(\d+)_input", label or "")
        if fan is None:
            return None
        event_type, device = "FAN_SPEED_READING", f"Fan {fan.group(1)}"
        details = {
            "fan": device, "speed_rpm": value, "sensor": label,
            "source": "hwmon:hwmon_attr_show",
        }
    else:
        return None

    return {
        "event_type": event_type,
        "timestamp_ns": int(raw.timestamp_ns),
        "device": device,
        "severity": severity,
        "event_details": details,
    }
