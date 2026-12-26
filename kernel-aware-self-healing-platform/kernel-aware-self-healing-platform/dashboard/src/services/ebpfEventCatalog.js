// Display text for kernel events. Keys are the names in EVENT_TYPES,
// backend/app/schemas/ebpf.py; the test checks that none is missing.
export const EVENT_CATALOG = {
  process_start: { name: "Process started", description: "A new process or thread was created." },
  process_exec: { name: "Program executed", description: "The process started running a new program." },
  process_exit: { name: "Process exited", description: "A process or thread ended." },
  signal_send: { name: "Signal sent", description: "A signal was sent to this process." },
  oom_kill: { name: "Out-of-memory kill", description: "The kernel chose this process to kill because memory ran out." },
  page_fault: { name: "Page fault", description: "The process accessed memory that was not mapped yet or not allowed." },
  mm_page_alloc: { name: "Memory pages allocated", description: "The kernel allocated memory pages." },
  mm_page_free: { name: "Memory pages freed", description: "The kernel freed memory pages." },
  mm_vmscan_direct_reclaim_begin: { name: "Direct memory reclaim", description: "The process had to wait while the kernel freed memory, a sign of memory pressure." },
  sched_switch: { name: "Context switch", description: "A CPU switched to running this task." },
  sched_wakeup: { name: "Task woken", description: "A sleeping task became ready to run." },
  sched_migrate_task: { name: "Task moved between CPUs", description: "The scheduler moved this task to another CPU." },
  block_io_latency: { name: "Slow disk request", description: "A disk request took longer than the agent's latency threshold." },
  block_rq_issue: { name: "Disk request issued", description: "A request was sent to the disk." },
  block_rq_complete: { name: "Disk request completed", description: "The disk finished a request." },
  block_rq_requeue: { name: "Disk request requeued", description: "A disk request was put back in the queue to be sent again." },
  tcp_connect: { name: "TCP connection attempted", description: "A connection attempt started. This does not show that it succeeded." },
  tcp_close: { name: "TCP connection closed", description: "A TCP connection was closed." },
  tcp_retransmit: { name: "TCP retransmission", description: "A TCP segment was sent again because it was not acknowledged." },
  tcp_reset: { name: "TCP connection reset", description: "A TCP connection was ended by a reset." },
  inet_sock_set_state: { name: "Socket state changed", description: "A network socket moved to a new connection state." },
  packet_drop: { name: "Packet dropped", description: "The kernel discarded a network packet." },
  thermal_temperature: { name: "Temperature reading", description: "The kernel updated the temperature of a thermal zone." },
  thermal_zone_trip: { name: "Temperature limit reached", description: "A thermal zone reached one of its temperature limits." },
  cooling_device_update: { name: "Cooling level changed", description: "The kernel set the level of a cooling device, such as a fan or CPU slowdown. Level 0 means no cooling." },
  nvme_async_event: { name: "SSD notice", description: "The NVMe drive reported an error, a health warning or another notice." },
  fan_speed_reading: { name: "Fan speed reading", description: "A program read this fan's speed from the kernel." },
  workqueue_execute_start: { name: "Kernel work started", description: "A kernel worker started a background task." },
  workqueue_execute_end: { name: "Kernel work finished", description: "A kernel worker finished a background task." },
}

const SIGNAL_NAMES = {
  1: "SIGHUP", 2: "SIGINT", 3: "SIGQUIT", 4: "SIGILL", 6: "SIGABRT", 7: "SIGBUS", 8: "SIGFPE", 9: "SIGKILL",
  10: "SIGUSR1", 11: "SIGSEGV", 12: "SIGUSR2", 13: "SIGPIPE", 14: "SIGALRM", 15: "SIGTERM",
  17: "SIGCHLD", 18: "SIGCONT", 19: "SIGSTOP", 20: "SIGTSTP",
}

const NVME_NOTICES = {
  error: "Error", smart_health: "Health warning", notice: "Notice",
  io_command_set: "I/O notice", vendor_specific: "Vendor notice",
  reliability_degraded: "Reliability degraded", temperature_threshold: "Temperature threshold",
  spare_below_threshold: "Spare space low",
}

const CATEGORY_NAMES = {
  cpu: "CPU", memory: "Memory", disk: "Disk", network: "Network", process: "Process",
  service: "Service", services: "Service", hardware: "Hardware", health: "Health", logs: "Log",
}

function typeOf(event) {
  return String(event.event_type || "").toLowerCase()
}

/** The first value that is a non-negative number, or null. */
function firstNumber(...values) {
  for (const value of values) {
    if (value === null || value === undefined || value === "") continue
    const number = Number(value)
    if (Number.isFinite(number) && number >= 0) return number
  }
  return null
}

export function eventName(event) {
  return EVENT_CATALOG[typeOf(event)]?.name || event.event_type || "Kernel event"
}

export function eventDescription(event) {
  return event.event_details?.description || EVENT_CATALOG[typeOf(event)]?.description || "Kernel event detected."
}

function tcpPort(type, details) {
  let port = firstNumber(details.destination_port, details.dport, details.port)
  if (port === null && type === "tcp_connect") {
    // The agent currently stores the destination port of tcp_connect under
    // "ip_version" (monitoring-agent/collectors/ebpf/ebpf_manager.py).
    const value = firstNumber(details.ip_version)
    if (value !== 4 && value !== 6) port = value
  }
  return port !== null && port >= 1 && port <= 65535 ? port : null
}

/** The most useful detail of an event as short text, or null if it is missing. */
export function eventHighlight(event) {
  const type = typeOf(event)
  const details = event.event_details || {}
  switch (type) {
    case "block_io_latency":
    case "block_rq_issue":
    case "block_rq_complete":
    case "block_rq_requeue": {
      const latency = firstNumber(event.latency_ms, details.latency_ms)
      if (latency === null) return null
      return `${latency >= 100 ? Math.round(latency) : Number(latency.toFixed(2))} ms`
    }
    case "tcp_connect":
    case "tcp_close":
    case "tcp_retransmit":
    case "tcp_reset": {
      const port = tcpPort(type, details)
      return port === null ? null : `Port ${port}`
    }
    case "signal_send": {
      const signal = firstNumber(details.signal)
      if (signal === null) return null
      return SIGNAL_NAMES[signal] ? `Signal ${signal} (${SIGNAL_NAMES[signal]})` : `Signal ${signal}`
    }
    case "sched_migrate_task": {
      const from = firstNumber(details.orig_cpu)
      const to = firstNumber(details.dest_cpu)
      if (from !== null && to !== null) return `CPU ${from} → ${to}`
      if (to !== null) return `To CPU ${to}`
      return from !== null ? `From CPU ${from}` : null
    }
    case "thermal_temperature": {
      // Not firstNumber: temperatures can be below zero.
      const celsius = details.temperature_celsius
      return typeof celsius === "number" ? `${Number(celsius.toFixed(1))} °C` : null
    }
    case "thermal_zone_trip":
      return ["active", "passive", "hot", "critical"].includes(details.trip_type) ? `${details.trip_type} limit` : null
    case "cooling_device_update": {
      const level = firstNumber(details.cooling_level)
      return level === null ? null : `Level ${level}`
    }
    case "fan_speed_reading": {
      const rpm = firstNumber(details.speed_rpm)
      return rpm === null ? null : `${rpm} RPM`
    }
    case "nvme_async_event":
      return NVME_NOTICES[details.health_issue] || NVME_NOTICES[details.notice_type] || null
    default:
      return null
  }
}

/** For example "Disk events, whole system" or "Process events, PID 1234". */
export function matchLabel(incident, response) {
  const category = String(incident?.category || incident?.monitor_type || "").toLowerCase()
  const name = CATEGORY_NAMES[category] || category || "Unknown"
  if (!response?.applicable) return `${name} alert`

  // The response names the scope but not the PID or service it matched, so
  // that value comes from the incident. It is only used as a label.
  const target = String(incident?.target || "")
  if (response.match_scope === "pid") {
    const pid = response.reason
      ? null
      : firstNumber(incident?.pid, incident?.detail?.pid, incident?.trigger?.pid, target.match(/@pid=(\d+)$/)?.[1])
    return `${name} events, ${pid ? `PID ${pid}` : "PID unknown"}`
  }
  if (response.match_scope === "service") {
    const service = target.split("@pid=")[0].trim().replace(/(\.service)+$/, "")
    return `${name} events, ${service && !response.reason ? `${service}.service` : "service unknown"}`
  }
  return `${name} events, ${response.match_scope === "system" ? "whole system" : response.match_scope}`
}
