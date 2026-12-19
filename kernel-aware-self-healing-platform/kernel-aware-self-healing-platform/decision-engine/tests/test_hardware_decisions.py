import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from engine.decision import STRATEGIES, get_strategy, make_decision
from engine.decision_strategies.hardware_decisions import HardwareDecision
from engine.decision_strategies.helth_decisions import HealthDecision
from engine.decision_strategies.memory_decisions import MemoryDecision
from main import evaluate_incident
from policies.policy_checker import check_policy


def _make_hardware_rule(
    *,
    rule_id=201,
    system_id=3,
    status="ENABLED",
    actions=None,
):
    return {
        "rule": {
            "id": rule_id,
            "system_id": system_id,
            "status": status,
            "severity": "Critical",
            "priority": "High",
            "monitor_type": "hardware",
        },
        "targets": [
            {
                "target_type": "Host",
                "target": "web-01.prod.local",
                "host": None,
            }
        ],
        "metrics": [
            {
                "id": 501,
                "metric": "hardware_cpu_average_temperature_celsius",
                "operator": "Greater Than (>)",
                "threshold": 80.0,
                "duration_seconds": 300,
            }
        ],
        "actions": (
            actions
            if actions is not None
            else [
                {
                    "action_type": "alert",
                    "automatic_execution": False,
                    "approval_required": "ALWAYS",
                    "allowed_during": "Always",
                }
            ]
        ),
        "notifications": [],
        "recovery": [],
    }


def _make_hardware_incident(
    *,
    rule_id=201,
    system_id=3,
    monitor_type="hardware",
    metric="hardware_cpu_average_temperature_celsius",
    operator="Greater Than (>)",
    threshold=80.0,
    value=88.5,
    target="host.docker.internal:8001",
):
    return {
        "incident_id": "INC-HW00000001",
        "fingerprint": "fp-hardware-0001",
        "rule_id": rule_id,
        "system_id": system_id,
        "monitor_type": monitor_type,
        "incident_type": monitor_type,
        "target_type": "Host",
        "target": target,
        "metric": metric,
        "value": value,
        "severity": "Critical",
        "priority": "High",
        "violated_metric": {
            "metric": metric,
            "operator": operator,
            "threshold": threshold,
            "duration_seconds": 300,
        },
    }


class HardwareDecisionTests(unittest.TestCase):

    def test_hardware_strategy_registered_without_altering_existing_strategies(self):
        self.assertIsInstance(STRATEGIES.get("hardware"), HardwareDecision)
        self.assertIsInstance(STRATEGIES.get("memory"), MemoryDecision)
        self.assertIsInstance(STRATEGIES.get("health"), HealthDecision)

    def test_hardware_alert_action_returns_notify(self):
        rule = _make_hardware_rule(
            actions=[
                {
                    "action_type": "alert",
                    "approval_required": "ALWAYS",
                    "allowed_during": "Always",
                }
            ]
        )
        incident = _make_hardware_incident()
        policy = check_policy(rule)

        result = make_decision(incident, rule, policy)

        self.assertEqual(
            result,
            {
                "decision": "NOTIFY",
                "Selected_action": "send-notification",
                "all_actions": ["alert"],
                "reason": "Hardware health threshold violation detected",
            },
        )

    def test_hardware_send_notification_action_returns_notify(self):
        rule = _make_hardware_rule(
            actions=[
                {
                    "action_type": "send-notification",
                    "approval_required": "NEVER",
                    "allowed_during": "Always",
                }
            ]
        )
        incident = _make_hardware_incident()
        policy = check_policy(rule)

        result = make_decision(incident, rule, policy)

        self.assertEqual(result["decision"], "NOTIFY")
        self.assertEqual(result["Selected_action"], "send-notification")
        self.assertEqual(result["all_actions"], ["send-notification"])

    def test_hardware_without_notification_action_returns_no_action(self):
        rule = _make_hardware_rule(
            actions=[
                {
                    "action_type": "create-incident",
                    "approval_required": "NEVER",
                    "allowed_during": "Always",
                }
            ]
        )
        incident = _make_hardware_incident()
        policy = check_policy(rule)

        result = make_decision(incident, rule, policy)

        self.assertEqual(
            result,
            {
                "decision": "NO_ACTION",
                "Selected_action": None,
                "all_actions": ["create-incident"],
                "reason": "No alert or notification action configured",
            },
        )

    def test_hardware_empty_actions_returns_no_action(self):
        rule = _make_hardware_rule(actions=[])
        incident = _make_hardware_incident()
        policy = check_policy(rule)

        result = make_decision(incident, rule, policy)

        self.assertEqual(result["decision"], "NO_ACTION")
        self.assertIsNone(result["Selected_action"])
        self.assertEqual(result["all_actions"], [])

    def test_strategy_routing_for_hardware_and_unknown_category(self):
        self.assertIsInstance(
            get_strategy({"monitor_type": "HARDWARE"}),
            HardwareDecision,
        )
        self.assertIsInstance(
            get_strategy({"incident_type": "hardware"}),
            HardwareDecision,
        )

        unknown = make_decision(
            {"monitor_type": "unknown_category"},
            _make_hardware_rule(),
            {"allowed": True},
        )
        self.assertEqual(
            unknown,
            {
                "decision": "NO_ACTION",
                "action": None,
                "reason": "No decision strategy available",
            },
        )

    def test_evaluate_incident_endpoint_flow_for_all_five_hardware_metrics(self):
        cases = [
            (
                "hardware_cpu_average_temperature_celsius",
                "Greater Than (>)",
                80.0,
                89.0,
                "host.docker.internal:8001",
            ),
            (
                "hardware_cpu_max_temperature_celsius",
                "Greater Than (>)",
                90.0,
                96.0,
                "host.docker.internal:8001",
            ),
            (
                "hardware_fan_speed_rpm",
                "Less Than (<)",
                1000.0,
                400.0,
                "host.docker.internal:8001 (Fan 1)",
            ),
            (
                "hardware_disk_temperature_celsius",
                "Greater Than (>)",
                55.0,
                64.0,
                "host.docker.internal:8001 (/dev/nvme0n1)",
            ),
            (
                "hardware_disk_power_on_hours",
                "Greater Than or Equal (>=)",
                40000.0,
                42000.0,
                "host.docker.internal:8001 (/dev/sda)",
            ),
        ]

        for metric, operator, threshold, value, target in cases:
            with self.subTest(metric=metric):
                rule = _make_hardware_rule(
                    actions=[
                        {
                            "action_type": "alert",
                            "approval_required": "ALWAYS",
                            "allowed_during": "Always",
                        }
                    ]
                )
                incident = _make_hardware_incident(
                    metric=metric,
                    operator=operator,
                    threshold=threshold,
                    value=value,
                    target=target,
                )

                with patch("main.load_rules", return_value=rule):
                    response = evaluate_incident(incident)

                self.assertEqual(response["outcome"], "APPROVAL_REQUIRED")
                self.assertEqual(response["incident_id"], incident["incident_id"])
                self.assertEqual(response["fingerprint"], incident["fingerprint"])
                self.assertEqual(response["publication"]["outcome"], "PUBLISH")
                self.assertEqual(response["decision"]["decision"], "NOTIFY")
                self.assertEqual(
                    response["decision"]["Selected_action"],
                    "send-notification",
                )
                self.assertEqual(response["policy"]["decision"], "WAIT_FOR_APPROVAL")

    def test_evaluate_incident_permitted_and_disabled_hardware_rules(self):
        permitted_rule = _make_hardware_rule(
            actions=[
                {
                    "action_type": "send-notification",
                    "approval_required": "NEVER",
                    "allowed_during": "Always",
                }
            ]
        )
        incident = _make_hardware_incident()

        with patch("main.load_rules", return_value=permitted_rule):
            permitted_res = evaluate_incident(incident)

        self.assertEqual(permitted_res["outcome"], "PERMITTED")
        self.assertEqual(permitted_res["publication"]["outcome"], "PUBLISH")
        self.assertEqual(permitted_res["decision"]["decision"], "NOTIFY")
        self.assertTrue(permitted_res["policy"]["allowed"])

        disabled_rule = _make_hardware_rule(status="DISABLED")
        with patch("main.load_rules", return_value=disabled_rule):
            disabled_res = evaluate_incident(incident)

        self.assertEqual(disabled_res["outcome"], "DENIED")
        self.assertEqual(disabled_res["publication"]["outcome"], "REJECT")
        self.assertEqual(disabled_res["decision"]["decision"], "NO_ACTION")
        self.assertFalse(disabled_res["policy"]["allowed"])

    def test_memory_decision_behavior_remains_unchanged(self):
        memory_rule = {
            "rule": {
                "id": 119,
                "system_id": 3,
                "status": "ENABLED",
                "monitor_type": "memory",
            },
            "actions": [
                {
                    "action_type": "alert",
                    "approval_required": "ALWAYS",
                    "allowed_during": "Always",
                }
            ],
        }
        memory_incident = {"monitor_type": "memory", "incident_type": "memory"}

        result = make_decision(memory_incident, memory_rule, check_policy(memory_rule))

        self.assertEqual(
            result,
            {
                "decision": "NOTIFY",
                "Selected_action": "send-notification",
                "all_actions": ["alert"],
                "reason": "High system memory usage detected",
            },
        )

        memory_rule_empty = {**memory_rule, "actions": []}
        result_empty = make_decision(
            memory_incident, memory_rule_empty, check_policy(memory_rule_empty)
        )
        self.assertEqual(
            result_empty,
            {
                "decision": "NO_ACTION",
                "Selected_action": None,
                "all_actions": [],
                "reason": "No alert or notification action configured",
            },
        )


if __name__ == "__main__":
    unittest.main()
