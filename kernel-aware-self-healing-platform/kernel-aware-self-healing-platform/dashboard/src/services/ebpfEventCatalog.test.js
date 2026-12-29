import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import test from "node:test"

import { EVENT_CATALOG, eventDescription, eventHighlight, eventName, matchLabel } from "./ebpfEventCatalog.js"

const highlight = (event_type, event_details, fields = {}) => eventHighlight({ event_type, event_details, ...fields })

test("every backend event type has a name and description", () => {
  const schema = readFileSync(new URL("../../../backend/app/schemas/ebpf.py", import.meta.url), "utf8")
  const block = schema.match(/EVENT_TYPES = \{([^}]*)\}/)[1]
  const types = new Set([...block.matchAll(/"([a-z_]+)"/g)].map(match => match[1]))
  assert.deepEqual(Object.keys(EVENT_CATALOG).sort(), [...types].sort())
  for (const { name, description } of Object.values(EVENT_CATALOG)) assert.ok(name && description)
})

test("tcp_connect is described as an attempt", () => {
  const text = `${eventName({ event_type: "tcp_connect" })} ${eventDescription({ event_type: "tcp_connect" })}`
  assert.match(text, /attempt/)
  assert.doesNotMatch(text, /established/)
})

test("highlights show the useful detail", () => {
  assert.equal(highlight("block_io_latency", {}, { latency_ms: 16.286164 }), "16.29 ms")
  assert.equal(highlight("block_rq_complete", { latency_ms: 250.4 }), "250 ms")
  assert.equal(highlight("tcp_retransmit", { destination_port: 443 }), "Port 443")
  assert.equal(highlight("tcp_connect", { ip_version: 5432 }), "Port 5432")
  assert.equal(highlight("signal_send", { signal: 9 }), "Signal 9 (SIGKILL)")
  assert.equal(highlight("signal_send", { signal: 40 }), "Signal 40")
  assert.equal(highlight("sched_migrate_task", { orig_cpu: 0, dest_cpu: 12 }), "CPU 0 → 12")
})

test("hardware highlights", () => {
  assert.equal(highlight("fan_speed_reading", { speed_rpm: 3555 }), "3555 RPM")
  assert.equal(highlight("thermal_temperature", { temperature_celsius: 82.06 }), "82.1 °C")
  assert.equal(highlight("thermal_temperature", { temperature_celsius: -5 }), "-5 °C")
  assert.equal(highlight("thermal_temperature", { temperature_celsius: null }), null)
  assert.equal(highlight("thermal_zone_trip", { trip_type: "critical" }), "critical limit")
  assert.equal(highlight("thermal_zone_trip", { trip_type: "unknown" }), null)
  assert.equal(highlight("cooling_device_update", { cooling_level: 0 }), "Level 0")
  assert.equal(highlight("nvme_async_event", { notice_type: "smart_health", health_issue: "temperature_threshold" }), "Temperature threshold")
  assert.equal(highlight("nvme_async_event", { notice_type: "error" }), "Error")
})

test("missing or unusable fields give no highlight", () => {
  for (const type of [...Object.keys(EVENT_CATALOG), "unknown", undefined]) {
    assert.equal(highlight(type, undefined), null)
    assert.equal(highlight(type, null, { latency_ms: null }), null)
  }
  assert.equal(highlight("tcp_connect", { ip_version: 4 }), null)
  assert.equal(highlight("tcp_retransmit", { destination_port: 0 }), null)
  assert.equal(highlight("signal_send", { signal: "?" }), null)
  assert.equal(highlight("sched_migrate_task", { dest_cpu: 3 }), "To CPU 3")
})

test("the label states the alert type and what was matched", () => {
  const applicable = match_scope => ({ applicable: true, match_scope, reason: null })
  assert.equal(matchLabel({ category: "disk" }, applicable("system")), "Disk events, whole system")
  assert.equal(matchLabel({ category: "process", pid: "1234" }, applicable("pid")), "Process events, PID 1234")
  assert.equal(matchLabel({ category: "process", target: "chrome@service=user@1000.service@pid=36" }, applicable("pid")), "Process events, PID 36")
  assert.equal(matchLabel({ category: "services", target: "nginx" }, applicable("service")), "Service events, nginx.service")
  assert.equal(matchLabel({ category: "process" }, { ...applicable("pid"), reason: "missing_pid" }), "Process events, PID unknown")
  assert.equal(matchLabel({ category: "hardware" }, applicable("system")), "Hardware events, whole system")
  assert.equal(matchLabel({ category: "health" }, { applicable: false, match_scope: null }), "Health alert")
  assert.equal(matchLabel({ category: "cpu" }, null), "CPU alert")
})
