import json
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from detection.detector import detect, strategies
from detection.strategies.generic_detector import GenericDetector
from detection.strategies.hardware_detector import HardwareDetector
from incident_management.manager import (
    _is_retryable_incident,
    incident_fingerprint,
)
from load_data.system_metrics.metrics_loader import (
    HARDWARE_METRICS_MAP,
    get_hardware_metrics,
)


class _FakeRedis:
    def __init__(self):
        self.store = {}

    def get(self, key):
        return self.store.get(key)

    def set(self, key, value, ex=None):
        self.store[key] = value
        return True

    def delete(self, key):
        return 1 if self.store.pop(key, None) is not None else 0


def _make_hardware_rule(
    *,
    metric_name="hardware_cpu_average_temperature_celsius",
    operator="Greater Than (>)",
    threshold=80.0,
    duration_seconds=30,
    rule_id=201,
    system_id=3,
    status="ENABLED",
    severity="Critical",
    priority="High",
    target_type="Host",
    target_name="web-01.prod.local",
    actions=None,
):
    return {
        "rule": {
            "id": rule_id,
            "system_id": system_id,
            "status": status,
            "severity": severity,
            "priority": priority,
            "monitor_type": "hardware",
        },
        "targets": [
            {
                "target_type": target_type,
                "target": target_name,
                "host": None,
            }
        ],
        "metrics": [
            {
                "id": 501,
                "metric": metric_name,
                "operator": operator,
                "threshold": threshold,
                "duration_seconds": duration_seconds,
            }
        ],
        "actions": actions if actions is not None else [
            {"action_type": "alert", "automatic_execution": False}
        ],
        "notifications": [],
        "recovery": [],
    }


class HardwareLoaderAndDetectorTests(unittest.TestCase):

    def test_hardware_metrics_map_contains_exact_five_metrics(self):
        self.assertEqual(
            HARDWARE_METRICS_MAP,
            {
                "hardware_cpu_average_temperature_celsius",
                "hardware_cpu_max_temperature_celsius",
                "hardware_fan_speed_rpm",
                "hardware_disk_temperature_celsius",
                "hardware_disk_power_on_hours",
            },
        )

    @patch("load_data.system_metrics.metrics_loader.query_prometheus", return_value=[])
    def test_get_hardware_metrics_supports_all_five_metrics(self, mock_query):
        for metric_name in sorted(HARDWARE_METRICS_MAP):
            with self.subTest(metric_name=metric_name):
                mock_query.reset_mock()
                get_hardware_metrics(system_id=3, metric_name=metric_name)
                mock_query.assert_called_once_with(
                    f'{metric_name}{{system_id="3"}}'
                )

    @patch("load_data.system_metrics.metrics_loader.query_prometheus")
    def test_get_hardware_metrics_rejects_unsupported_metric(self, mock_query):
        with self.assertRaisesRegex(ValueError, "Unsupported hardware metric"):
            get_hardware_metrics(
                system_id=3,
                metric_name="hardware_cpu_package_temperature_celsius",
            )
        mock_query.assert_not_called()

    def test_detector_registration_and_retry_support(self):
        self.assertIsInstance(strategies.get("hardware"), HardwareDetector)
        self.assertIsInstance(strategies.get("health"), GenericDetector)

        self.assertTrue(
            _is_retryable_incident(
                {
                    "monitor_type": "hardware",
                    "status": "OPEN",
                    "_backend_pending_event": "opened",
                }
            )
        )

    def test_all_five_supported_metrics_create_expected_incidents(self):
        cases = [
            (
                "hardware_cpu_average_temperature_celsius",
                "Greater Than (>)",
                80.0,
                86.5,
                {"instance": "host.docker.internal:8001"},
                "host.docker.internal:8001",
                None,
            ),
            (
                "hardware_cpu_max_temperature_celsius",
                "Greater Than or Equal (>=)",
                90.0,
                92.0,
                {"instance": "host.docker.internal:8001"},
                "host.docker.internal:8001",
                None,
            ),
            (
                "hardware_fan_speed_rpm",
                "Less Than (<)",
                1000.0,
                450.0,
                {"instance": "host.docker.internal:8001", "fan": "Fan 1"},
                "host.docker.internal:8001 (Fan 1)",
                ("fan", "Fan 1"),
            ),
            (
                "hardware_disk_temperature_celsius",
                "Greater Than (>)",
                55.0,
                63.0,
                {"instance": "host.docker.internal:8001", "device": "/dev/nvme0n1"},
                "host.docker.internal:8001 (/dev/nvme0n1)",
                ("device", "/dev/nvme0n1"),
            ),
            (
                "hardware_disk_power_on_hours",
                "Greater Than or Equal (>=)",
                40000.0,
                45210.0,
                {"instance": "host.docker.internal:8001", "device": "/dev/sda"},
                "host.docker.internal:8001 (/dev/sda)",
                ("device", "/dev/sda"),
            ),
        ]

        for (
            metric_name,
            operator,
            threshold,
            observed_value,
            series_labels,
            expected_target,
            expected_sensor,
        ) in cases:
            with self.subTest(metric_name=metric_name):
                rule = _make_hardware_rule(
                    metric_name=metric_name,
                    operator=operator,
                    threshold=threshold,
                    duration_seconds=0,
                )
                fake_results = [
                    {
                        "metric": {
                            "__name__": metric_name,
                            "system_id": "3",
                            **series_labels,
                        },
                        "value": [1700000000, str(observed_value)],
                    }
                ]

                with (
                    patch(
                        "detection.strategies.hardware_detector.get_hardware_metrics",
                        return_value=fake_results,
                    ) as mock_metrics,
                    patch(
                        "detection.strategies.hardware_detector.check_duration",
                        return_value=True,
                    ) as mock_duration,
                    patch(
                        "detection.strategies.hardware_detector.duration_snapshot",
                        return_value=("COMPLETED", 0.0, 0.0),
                    ),
                    patch(
                        "detection.strategies.hardware_detector.manage_incidents"
                    ) as mock_manage,
                ):
                    detect(rule)

                    mock_metrics.assert_called_once_with(
                        system_id=3,
                        metric_name=metric_name,
                    )
                    mock_duration.assert_called_once()
                    identity = mock_duration.call_args.args[0]
                    self.assertEqual(identity["category"], "hardware")
                    self.assertEqual(identity["target"], expected_target)
                    if expected_sensor is None:
                        self.assertNotIn("fan", identity)
                        self.assertNotIn("device", identity)
                    else:
                        self.assertEqual(identity[expected_sensor[0]], expected_sensor[1])

                    mock_manage.assert_called_once()
                    incident = mock_manage.call_args.args[0]
                    self.assertEqual(mock_manage.call_args.kwargs, {"condition_violated": True})
                    self.assertEqual(incident["rule_id"], 201)
                    self.assertEqual(incident["system_id"], 3)
                    self.assertEqual(incident["monitor_type"], "hardware")
                    self.assertEqual(incident["incident_type"], "hardware")
                    self.assertEqual(incident["severity"], "Critical")
                    self.assertEqual(incident["priority"], "High")
                    self.assertEqual(incident["target_type"], "Host")
                    self.assertEqual(incident["target"], expected_target)
                    self.assertIsNone(incident["pid"])
                    self.assertEqual(incident["actions"], rule["actions"])
                    self.assertEqual(incident["metric"], metric_name)
                    self.assertEqual(incident["violated_metric"], rule["metrics"][0])
                    self.assertEqual(incident["value"], float(observed_value))

    def test_detector_skips_unsupported_hardware_metric(self):
        rule = _make_hardware_rule(
            metric_name="hardware_cpu_package_temperature_celsius",
            threshold=80.0,
        )

        with (
            patch(
                "detection.strategies.hardware_detector.get_hardware_metrics"
            ) as mock_metrics,
            patch(
                "detection.strategies.hardware_detector.manage_incidents"
            ) as mock_manage,
        ):
            HardwareDetector().detect(rule)
            mock_metrics.assert_not_called()
            mock_manage.assert_not_called()

    def test_duration_not_reached_then_reached_then_recovery(self):
        fake_redis = _FakeRedis()
        rule = _make_hardware_rule(
            metric_name="hardware_cpu_average_temperature_celsius",
            operator="Greater Than (>)",
            threshold=80.0,
            duration_seconds=30,
        )
        violated_sample = [
            {
                "metric": {
                    "__name__": "hardware_cpu_average_temperature_celsius",
                    "system_id": "3",
                    "instance": "host.docker.internal:8001",
                },
                "value": [100, "85.0"],
            }
        ]
        recovered_sample = [
            {
                "metric": {
                    "__name__": "hardware_cpu_average_temperature_celsius",
                    "system_id": "3",
                    "instance": "host.docker.internal:8001",
                },
                "value": [140, "62.0"],
            }
        ]

        detector = HardwareDetector()

        with (
            patch("detection.duration.redis_client", fake_redis),
            patch(
                "detection.strategies.hardware_detector.manage_incidents"
            ) as mock_manage,
        ):
            # t = 100: violation begins, timer starts, duration not reached.
            with (
                patch("detection.duration.time.time", return_value=100.0),
                patch(
                    "detection.strategies.hardware_detector.get_hardware_metrics",
                    return_value=violated_sample,
                ),
            ):
                detector.detect(rule)
                self.assertEqual(len(fake_redis.store), 1)
                mock_manage.assert_not_called()

            # t = 120: still violated, only 20s elapsed (< 30s).
            with (
                patch("detection.duration.time.time", return_value=120.0),
                patch(
                    "detection.strategies.hardware_detector.get_hardware_metrics",
                    return_value=violated_sample,
                ),
            ):
                detector.detect(rule)
                mock_manage.assert_not_called()

            # t = 130: 30s elapsed -> incident opened.
            with (
                patch("detection.duration.time.time", return_value=130.0),
                patch(
                    "detection.strategies.hardware_detector.get_hardware_metrics",
                    return_value=violated_sample,
                ),
            ):
                detector.detect(rule)
                mock_manage.assert_called_once()
                opened_incident = mock_manage.call_args.args[0]
                self.assertEqual(mock_manage.call_args.kwargs, {"condition_violated": True})

            # t = 140: value drops below threshold -> timer cleared & incident resolved
            # with the exact same fingerprint as the opened incident.
            mock_manage.reset_mock()
            with (
                patch("detection.duration.time.time", return_value=140.0),
                patch(
                    "detection.strategies.hardware_detector.get_hardware_metrics",
                    return_value=recovered_sample,
                ),
            ):
                detector.detect(rule)
                self.assertEqual(len(fake_redis.store), 0)
                mock_manage.assert_called_once()
                resolved_metadata = mock_manage.call_args.args[0]
                self.assertEqual(mock_manage.call_args.kwargs, {"condition_violated": False})
                self.assertEqual(
                    incident_fingerprint(opened_incident),
                    incident_fingerprint(resolved_metadata),
                )

    def test_multiple_fans_have_independent_timers_and_incidents(self):
        fake_redis = _FakeRedis()
        rule = _make_hardware_rule(
            metric_name="hardware_fan_speed_rpm",
            operator="Less Than (<)",
            threshold=1000.0,
            duration_seconds=30,
        )
        samples = [
            {
                "metric": {
                    "__name__": "hardware_fan_speed_rpm",
                    "system_id": "3",
                    "instance": "host.docker.internal:8001",
                    "fan": "Fan 1",
                },
                "value": [100, "400"],
            },
            {
                "metric": {
                    "__name__": "hardware_fan_speed_rpm",
                    "system_id": "3",
                    "instance": "host.docker.internal:8001",
                    "fan": "Fan 2",
                },
                "value": [100, "2400"],
            },
        ]

        detector = HardwareDetector()

        with (
            patch("detection.duration.redis_client", fake_redis),
            patch(
                "detection.strategies.hardware_detector.get_hardware_metrics",
                return_value=samples,
            ),
            patch(
                "detection.strategies.hardware_detector.manage_incidents"
            ) as mock_manage,
        ):
            # t = 100: Fan 1 starts timer; Fan 2 is healthy and must NOT clear Fan 1's timer.
            with patch("detection.duration.time.time", return_value=100.0):
                detector.detect(rule)

            self.assertEqual(len(fake_redis.store), 1)
            fan1_timer_key = next(iter(fake_redis.store.keys()))
            self.assertEqual(mock_manage.call_count, 1)
            fan2_resolve = mock_manage.call_args.args[0]
            self.assertEqual(mock_manage.call_args.kwargs, {"condition_violated": False})
            self.assertEqual(fan2_resolve["target"], "host.docker.internal:8001 (Fan 2)")

            # t = 135: Fan 1's untouched timer reaches duration and opens an incident
            # with a distinct fingerprint from Fan 2's resolution payload.
            mock_manage.reset_mock()
            with patch("detection.duration.time.time", return_value=135.0):
                detector.detect(rule)

            self.assertIn(fan1_timer_key, fake_redis.store)
            self.assertEqual(mock_manage.call_count, 2)
            opened_call = mock_manage.call_args_list[0]
            fan2_call = mock_manage.call_args_list[1]

            self.assertEqual(opened_call.kwargs, {"condition_violated": True})
            self.assertEqual(opened_call.args[0]["target"], "host.docker.internal:8001 (Fan 1)")
            self.assertEqual(fan2_call.kwargs, {"condition_violated": False})
            self.assertEqual(fan2_call.args[0]["target"], "host.docker.internal:8001 (Fan 2)")
            self.assertNotEqual(
                incident_fingerprint(opened_call.args[0]),
                incident_fingerprint(fan2_call.args[0]),
            )

    def test_multiple_disks_have_independent_timers_and_incidents(self):
        fake_redis = _FakeRedis()
        rule = _make_hardware_rule(
            metric_name="hardware_disk_temperature_celsius",
            operator="Greater Than (>)",
            threshold=55.0,
            duration_seconds=30,
        )
        samples = [
            {
                "metric": {
                    "__name__": "hardware_disk_temperature_celsius",
                    "system_id": "3",
                    "instance": "host.docker.internal:8001",
                    "device": "/dev/sda",
                },
                "value": [100, "65"],
            },
            {
                "metric": {
                    "__name__": "hardware_disk_temperature_celsius",
                    "system_id": "3",
                    "instance": "host.docker.internal:8001",
                    "device": "/dev/nvme0n1",
                },
                "value": [100, "38"],
            },
        ]

        detector = HardwareDetector()

        with (
            patch("detection.duration.redis_client", fake_redis),
            patch(
                "detection.strategies.hardware_detector.get_hardware_metrics",
                return_value=samples,
            ),
            patch(
                "detection.strategies.hardware_detector.manage_incidents"
            ) as mock_manage,
        ):
            # t = 200: /dev/sda starts timer; /dev/nvme0n1 is healthy and must NOT clear /dev/sda's timer.
            with patch("detection.duration.time.time", return_value=200.0):
                detector.detect(rule)

            self.assertEqual(len(fake_redis.store), 1)
            sda_timer_key = next(iter(fake_redis.store.keys()))

            # t = 230: /dev/sda reaches 30s and opens an incident while /dev/nvme0n1 resolves only itself.
            mock_manage.reset_mock()
            with patch("detection.duration.time.time", return_value=230.0):
                detector.detect(rule)

            self.assertIn(sda_timer_key, fake_redis.store)
            self.assertEqual(mock_manage.call_count, 2)
            sda_call = mock_manage.call_args_list[0]
            nvme_call = mock_manage.call_args_list[1]

            self.assertEqual(sda_call.kwargs, {"condition_violated": True})
            self.assertEqual(sda_call.args[0]["target"], "host.docker.internal:8001 (/dev/sda)")
            self.assertEqual(nvme_call.kwargs, {"condition_violated": False})
            self.assertEqual(nvme_call.args[0]["target"], "host.docker.internal:8001 (/dev/nvme0n1)")
            self.assertNotEqual(
                incident_fingerprint(sda_call.args[0]),
                incident_fingerprint(nvme_call.args[0]),
            )

    def test_absent_sensor_label_is_not_invented(self):
        rule = _make_hardware_rule(
            metric_name="hardware_fan_speed_rpm",
            operator="Less Than (<)",
            threshold=1000.0,
            duration_seconds=0,
        )
        sample_without_fan_label = [
            {
                "metric": {
                    "__name__": "hardware_fan_speed_rpm",
                    "system_id": "3",
                },
                "value": [100, "500"],
            }
        ]

        with (
            patch(
                "detection.strategies.hardware_detector.get_hardware_metrics",
                return_value=sample_without_fan_label,
            ),
            patch(
                "detection.strategies.hardware_detector.check_duration",
                return_value=True,
            ) as mock_duration,
            patch(
                "detection.strategies.hardware_detector.duration_snapshot",
                return_value=("COMPLETED", 0.0, 0.0),
            ),
            patch(
                "detection.strategies.hardware_detector.manage_incidents"
            ) as mock_manage,
        ):
            HardwareDetector().detect(rule)

            identity = mock_duration.call_args.args[0]
            self.assertEqual(identity["target"], "web-01.prod.local")
            self.assertNotIn("fan", identity)

            incident = mock_manage.call_args.args[0]
            self.assertEqual(incident["target"], "web-01.prod.local")

    def test_none_duration_seconds_and_whitespace_operator_trigger_immediately(self):
        fake_redis = _FakeRedis()
        rule = _make_hardware_rule(
            metric_name="hardware_cpu_average_temperature_celsius",
            operator="  Greater Than (>)  ",
            threshold=80.0,
            duration_seconds=None,
        )
        sample = [
            {
                "metric": {
                    "__name__": "hardware_cpu_average_temperature_celsius",
                    "system_id": "3",
                    "instance": "host.docker.internal:8001",
                },
                "value": [100, "84.2"],
            }
        ]

        with (
            patch("detection.duration.redis_client", fake_redis),
            patch("detection.duration.time.time", return_value=100.0),
            patch(
                "detection.strategies.hardware_detector.get_hardware_metrics",
                return_value=sample,
            ),
            patch(
                "detection.strategies.hardware_detector.manage_incidents"
            ) as mock_manage,
        ):
            HardwareDetector().detect(rule)

            mock_manage.assert_called_once()
            self.assertEqual(mock_manage.call_args.kwargs, {"condition_violated": True})
            incident = mock_manage.call_args.args[0]
            self.assertEqual(incident["value"], 84.2)

    def test_empty_and_malformed_prometheus_results_are_ignored_safely(self):
        rule = _make_hardware_rule(
            metric_name="hardware_cpu_average_temperature_celsius",
            operator="Greater Than (>)",
            threshold=80.0,
            duration_seconds=0,
        )
        bad_results = [
            [],
            None,
            "not-a-list",
            ["not-a-dict"],
            [{"metric": {"instance": "host:8001"}}],
            [{"metric": {"instance": "host:8001"}, "value": None}],
            [{"metric": {"instance": "host:8001"}, "value": [100]}],
            [{"metric": {"instance": "host:8001"}, "value": [100, "not-a-number"]}],
            [{"metric": {"instance": "host:8001"}, "value": [100, None]}],
            [{"metric": {"instance": "host:8001"}, "value": [100, True]}],
            [{"metric": {"instance": "host:8001"}, "value": [100, "NaN"]}],
            [{"metric": {"instance": "host:8001"}, "value": [100, "Inf"]}],
            [{"metric": {"instance": "host:8001"}, "value": [100, "-Inf"]}],
            [{"metric": {"instance": "host:8001"}, "value": [100, float("nan")]}],
            [{"metric": {"instance": "host:8001"}, "value": [100, float("inf")]}],
        ]

        detector = HardwareDetector()

        for payload in bad_results:
            with self.subTest(payload=payload):
                with (
                    patch(
                        "detection.strategies.hardware_detector.get_hardware_metrics",
                        return_value=payload,
                    ),
                    patch(
                        "detection.strategies.hardware_detector.manage_incidents"
                    ) as mock_manage,
                ):
                    detector.detect(rule)
                    mock_manage.assert_not_called()

    def test_disabled_rule_and_null_or_malformed_metrics_list_are_ignored(self):
        disabled_rule = _make_hardware_rule(status="DISABLED")
        null_metrics_rule = _make_hardware_rule()
        null_metrics_rule["metrics"] = None
        missing_metrics_rule = _make_hardware_rule()
        missing_metrics_rule.pop("metrics")
        malformed_metrics_list_rule = _make_hardware_rule()
        malformed_metrics_list_rule["metrics"] = "not-a-list"
        malformed_metric_entry_rule = _make_hardware_rule()
        malformed_metric_entry_rule["metrics"] = ["not-a-dict", None]

        detector = HardwareDetector()

        for rule in (
            disabled_rule,
            null_metrics_rule,
            missing_metrics_rule,
            malformed_metrics_list_rule,
            malformed_metric_entry_rule,
        ):
            with (
                patch(
                    "detection.strategies.hardware_detector.get_hardware_metrics"
                ) as mock_metrics,
                patch(
                    "detection.strategies.hardware_detector.manage_incidents"
                ) as mock_manage,
            ):
                detector.detect(rule)
                mock_metrics.assert_not_called()
                mock_manage.assert_not_called()

    def _run_real_manage_incidents_multi_sensor_test(
        self,
        *,
        metric_name,
        operator,
        threshold,
        label_name,
        failing_sensor,
        healthy_sensor,
        failing_value,
        healthy_value,
        recovered_value,
    ):
        fake_redis = _FakeRedis()
        rule = _make_hardware_rule(
            metric_name=metric_name,
            operator=operator,
            threshold=threshold,
            duration_seconds=30,
        )

        decision_calls = []
        backend_calls = []

        def fake_decision_post(url, *args, **kwargs):
            payload = kwargs["json"]
            decision_calls.append((url, payload))
            response_body = {
                "incident_id": payload["incident_id"],
                "fingerprint": payload["fingerprint"],
                "outcome": "PERMITTED",
                "publication": {
                    "outcome": "PUBLISH",
                    "reason": "Hardware multi-sensor integration test",
                },
                "decision": {
                    "decision": "NOTIFY",
                    "Selected_action": "send-notification",
                    "reason": "Hardware threshold violated",
                },
                "policy": {
                    "allowed": True,
                    "reason": "ALLOWED",
                },
            }
            return SimpleNamespace(
                status_code=200,
                text=json.dumps(response_body),
                raise_for_status=lambda: None,
                json=lambda: response_body,
            )

        def fake_backend_post(url, *args, **kwargs):
            payload = kwargs["json"]
            backend_calls.append((url, payload))
            inc_id = payload["incident_detail"]["incident_id"]
            response_body = {
                "status": "success",
                "event": payload["event"],
                "incident": {
                    "incident_id": inc_id,
                    "id": inc_id,
                    "status": payload["incident_detail"]["status"],
                },
            }
            return SimpleNamespace(
                status_code=200,
                text=json.dumps(response_body),
                raise_for_status=lambda: None,
                json=lambda: response_body,
            )

        def build_samples(sensor1_val, sensor2_val):
            return [
                {
                    "metric": {
                        "__name__": metric_name,
                        "system_id": "3",
                        "instance": "host.docker.internal:8001",
                        label_name: failing_sensor,
                    },
                    "value": [100, str(sensor1_val)],
                },
                {
                    "metric": {
                        "__name__": metric_name,
                        "system_id": "3",
                        "instance": "host.docker.internal:8001",
                        label_name: healthy_sensor,
                    },
                    "value": [100, str(sensor2_val)],
                },
            ]

        def fake_http_post(url, *args, **kwargs):
            if url.rstrip("/").endswith("/decisions"):
                return fake_decision_post(url, *args, **kwargs)
            if url.rstrip("/").endswith("/alert_incidents"):
                return fake_backend_post(url, *args, **kwargs)
            raise AssertionError(f"Unexpected HTTP POST URL: {url}")

        detector = HardwareDetector()

        with (
            patch("detection.duration.redis_client", fake_redis),
            patch("incident_management.manager.redis_client", fake_redis),
            patch("requests.post", side_effect=fake_http_post),
        ):
            # 1. t = 100: failing sensor starts timer; healthy sensor does not interfere.
            with (
                patch("detection.duration.time.time", return_value=100.0),
                patch(
                    "detection.strategies.hardware_detector.get_hardware_metrics",
                    return_value=build_samples(failing_value, healthy_value),
                ),
            ):
                detector.detect(rule)

            self.assertEqual(len(decision_calls), 0)
            self.assertEqual(len(backend_calls), 0)

            # 2. t = 135: failing sensor reaches 30s -> real manage_incidents() opens incident;
            #    healthy sensor runs right after in the same cycle and must NOT resolve it.
            with (
                patch("detection.duration.time.time", return_value=135.0),
                patch(
                    "detection.strategies.hardware_detector.get_hardware_metrics",
                    return_value=build_samples(failing_value, healthy_value),
                ),
            ):
                detector.detect(rule)

            self.assertEqual(len(decision_calls), 1)
            self.assertEqual(len(backend_calls), 1)
            self.assertEqual(backend_calls[0][1]["event"], "opened")
            opened_detail = backend_calls[0][1]["incident_detail"]
            expected_target = f"host.docker.internal:8001 ({failing_sensor})"
            self.assertEqual(opened_detail["target"], expected_target)
            self.assertEqual(opened_detail["monitor_type"], "hardware")
            opened_incident_id = opened_detail["incident_id"]

            active_keys = [
                k for k in fake_redis.store if k.startswith("incident:active:")
            ]
            self.assertEqual(len(active_keys), 1)
            stored_active = json.loads(fake_redis.store[active_keys[0]])
            self.assertEqual(stored_active["incident_id"], opened_incident_id)
            self.assertEqual(stored_active["status"], "OPEN")

            # 3. t = 150: healthy sensor runs alone -> must STILL not resolve failing sensor's incident.
            with (
                patch("detection.duration.time.time", return_value=150.0),
                patch(
                    "detection.strategies.hardware_detector.get_hardware_metrics",
                    return_value=[build_samples(failing_value, healthy_value)[1]],
                ),
            ):
                detector.detect(rule)

            self.assertIn(active_keys[0], fake_redis.store)
            self.assertEqual(len(backend_calls), 1)

            # 4. t = 165: failing sensor recovers -> its incident resolves and is removed from Redis.
            with (
                patch("detection.duration.time.time", return_value=165.0),
                patch(
                    "detection.strategies.hardware_detector.get_hardware_metrics",
                    return_value=build_samples(recovered_value, healthy_value),
                ),
            ):
                detector.detect(rule)

            self.assertNotIn(active_keys[0], fake_redis.store)
            self.assertEqual(len(backend_calls), 2)
            self.assertEqual(backend_calls[1][1]["event"], "resolved")
            self.assertEqual(
                backend_calls[1][1]["incident_detail"]["incident_id"],
                opened_incident_id,
            )
            self.assertEqual(
                backend_calls[1][1]["incident_detail"]["target"],
                expected_target,
            )

    def test_real_manage_incidents_multi_fan_isolation_and_recovery(self):
        self._run_real_manage_incidents_multi_sensor_test(
            metric_name="hardware_fan_speed_rpm",
            operator="Less Than (<)",
            threshold=1000.0,
            label_name="fan",
            failing_sensor="Fan 1",
            healthy_sensor="Fan 2",
            failing_value=400,
            healthy_value=2400,
            recovered_value=2100,
        )

    def test_real_manage_incidents_multi_disk_isolation_and_recovery(self):
        self._run_real_manage_incidents_multi_sensor_test(
            metric_name="hardware_disk_temperature_celsius",
            operator="Greater Than (>)",
            threshold=55.0,
            label_name="device",
            failing_sensor="/dev/sda",
            healthy_sensor="/dev/nvme0n1",
            failing_value=66,
            healthy_value=38,
            recovered_value=42,
        )


if __name__ == "__main__":
    unittest.main()
