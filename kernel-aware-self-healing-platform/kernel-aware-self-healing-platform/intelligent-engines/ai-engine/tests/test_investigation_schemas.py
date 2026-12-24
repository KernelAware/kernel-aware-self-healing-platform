import unittest
from datetime import datetime, timezone

from pydantic import ValidationError

from app.schemas.events import AnomalyEvent
from app.schemas.investigation import (
    InvestigationEvidence,
    InvestigationResult,
    RemediationRecommendation,
)


class TestAnomalyEvent(unittest.TestCase):

    def setUp(self):
        self.event = {
            "event_id": "anomaly-001",
            "event_type": "infrastructure_anomaly",
            "system_id": 3,
            "detected_at": datetime.now(timezone.utc),
            "category": "cpu",
            "target": "system",
            "metric": "cpu_usage_percent",
            "observed_value": 95.6,
            "anomaly_score": 0.92,
            "severity": "critical",
            "metadata": {
                "detection_model": "isolation_forest"
            },
        }

    def test_valid_event(self):
        result = AnomalyEvent(**self.event)

        self.assertEqual(result.system_id, 3)
        self.assertEqual(result.severity, "critical")

    def test_rejects_invalid_system_id(self):
        self.event["system_id"] = 0

        with self.assertRaises(ValidationError):
            AnomalyEvent(**self.event)

    def test_rejects_invalid_anomaly_score(self):
        self.event["anomaly_score"] = 1.5

        with self.assertRaises(ValidationError):
            AnomalyEvent(**self.event)

    def test_rejects_invalid_severity(self):
        self.event["severity"] = "extreme"

        with self.assertRaises(ValidationError):
            AnomalyEvent(**self.event)

    def test_rejects_unexpected_fields(self):
        self.event["unexpected_field"] = "invalid"

        with self.assertRaises(ValidationError):
            AnomalyEvent(**self.event)


class TestInvestigationResult(unittest.TestCase):

    def setUp(self):
        self.result = {
            "investigation_id": "investigation-001",
            "event_id": "anomaly-001",
            "system_id": 3,
            "investigated_at": datetime.now(timezone.utc),
            "status": "completed",
            "summary": "High CPU utilization detected.",
            "root_cause": "A resource-intensive process is consuming CPU.",
            "confidence": 0.95,
            "evidence": [
                {
                    "source": "prometheus",
                    "description": "CPU utilization reached 95.6%.",
                    "metric_name": "cpu_usage_percent",
                    "observed_value": 95.6,
                }
            ],
            "recommendations": [
                {
                    "title": "Investigate resource-intensive process",
                    "description": "Inspect the processes consuming CPU.",
                    "action_type": "process_investigation",
                    "target": "system",
                    "risk_level": "low",
                }
            ],
            "limitations": [],
        }

    def test_valid_investigation_result(self):
        result = InvestigationResult(**self.result)

        self.assertEqual(result.system_id, 3)
        self.assertEqual(result.status, "completed")
        self.assertEqual(len(result.evidence), 1)
        self.assertEqual(len(result.recommendations), 1)

    def test_rejects_invalid_confidence(self):
        self.result["confidence"] = 1.5

        with self.assertRaises(ValidationError):
            InvestigationResult(**self.result)

    def test_rejects_invalid_status(self):
        self.result["status"] = "approved"

        with self.assertRaises(ValidationError):
            InvestigationResult(**self.result)

    def test_evidence_validation(self):
        with self.assertRaises(ValidationError):
            InvestigationEvidence(
                source="unknown",
                description="Invalid evidence source",
            )

    def test_recommendation_validation(self):
        with self.assertRaises(ValidationError):
            RemediationRecommendation(
                title="Test",
                description="Test recommendation",
                action_type="test",
                target="system",
                risk_level="unknown",
            )


if __name__ == "__main__":
    unittest.main()