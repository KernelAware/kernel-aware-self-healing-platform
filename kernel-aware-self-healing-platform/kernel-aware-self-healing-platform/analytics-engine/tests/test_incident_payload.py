import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from incident_management import manager

INCIDENT = {
    "incident_id": "INC-1", "system_id": 3, "monitor_type": "cpu", "target": "host",
    "created_at": "2026-12-24T00:00:00+00:00", "updated_at": "2026-12-24T00:00:00+00:00",
    "_backend_attempts": 2,
}


class IncidentPayloadTests(unittest.TestCase):
    def test_payloads_are_built_without_fetching_events(self):
        with patch("requests.sessions.Session.request", side_effect=AssertionError("unexpected HTTP call")):
            published = manager._publishable_incident(INCIDENT)
            decision = manager._decision_payload(INCIDENT)
        self.assertEqual(published, {k: v for k, v in INCIDENT.items() if k != "_backend_attempts"})
        self.assertNotIn("ebpf_events", decision)


if __name__ == "__main__":
    unittest.main()
