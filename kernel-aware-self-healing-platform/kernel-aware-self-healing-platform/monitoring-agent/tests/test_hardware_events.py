"""Tests for hardware event decoding. Loading the probes needs root and BCC."""

import importlib
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace

# Import the modules without the package __init__, which needs BCC.
_DIR = Path(__file__).resolve().parents[1] / "collectors" / "ebpf"
_package = types.ModuleType("ebpf_under_test")
_package.__path__ = [str(_DIR)]
sys.modules["ebpf_under_test"] = _package
hardware_events = importlib.import_module("ebpf_under_test.hardware_events")
event_reader = importlib.import_module("ebpf_under_test.event_reader")


def decode(event_type, value, previous=0, number=0, label=b""):
    raw = SimpleNamespace(
        event_type=event_type, value=value, previous=previous, id=number,
        label=label.ljust(32, b"\0"), timestamp_ns=0,
    )
    return event_reader.event_from_bcc(hardware_events.decode_hardware_event(raw), 3)


class HardwareEventTests(unittest.TestCase):
    def test_temperature(self):
        event = decode(1, 82050, 79000, 5, b"TCPU")
        self.assertEqual((event["event_type"], event["device"], event["pid"], event["severity"]),
                         ("thermal_temperature", "TCPU", None, "info"))
        self.assertEqual(event["event_details"]["temperature_celsius"], 82.05)
        self.assertIsNone(decode(1, 50000, -274000)["event_details"]["previous_celsius"])

    def test_trip_severity_follows_the_limit_type(self):
        for number, name, severity in ((0, "active", "warning"), (1, "passive", "warning"),
                                       (2, "hot", "error"), (3, "critical", "critical"), (9, "unknown", "warning")):
            event = decode(2, 0, number, 5, b"TCPU")
            self.assertEqual((event["event_details"]["trip_type"], event["severity"]), (name, severity))

    def test_cooling(self):
        event = decode(3, 3, label=b"Processor")
        self.assertEqual((event["event_type"], event["device"], event["event_details"]["cooling_level"]),
                         ("cooling_device_update", "Processor", 3))

    def test_nvme_result_bits(self):
        event = decode(4, 0x020101)  # SMART log page, temperature threshold, health
        details = event["event_details"]
        self.assertEqual((event["device"], event["severity"]), ("nvme0", "warning"))
        self.assertEqual((details["notice_type"], details["health_issue"], details["log_page"]),
                         ("smart_health", "temperature_threshold", 2))
        self.assertEqual(decode(4, 0x010000)["severity"], "error")
        self.assertNotIn("health_issue", decode(4, 0x040002)["event_details"])

    def test_fan_speed(self):
        event = decode(5, 3555, number=1, label=b"fan1_input")
        self.assertEqual((event["event_type"], event["device"], event["event_details"]["speed_rpm"]),
                         ("fan_speed_reading", "Fan 1", 3555))

    def test_fan_settings_are_not_speeds(self):
        self.assertIsNone(hardware_events.decode_hardware_event(
            SimpleNamespace(event_type=5, value=5000, previous=0, id=1, label=b"fan1_max", timestamp_ns=0)))

    def test_unknown_event_is_ignored(self):
        self.assertIsNone(hardware_events.decode_hardware_event(
            SimpleNamespace(event_type=99, value=0, previous=0, id=0, label=b"", timestamp_ns=0)))

    def test_only_available_tracepoints_are_loaded(self):
        source, missing = hardware_events.build_program(lambda category, _event: category != "nvme")
        self.assertIn("thermal_zone_trip", source)
        self.assertNotIn("nvme_async_event", source)
        self.assertEqual(missing, ["nvme:nvme_async_event"])
        self.assertIsNone(hardware_events.build_program(lambda *_: False)[0])


if __name__ == "__main__":
    unittest.main()
