import unittest
from unittest.mock import Mock, patch

import requests

from app.clients.prometheus_client import (
    PrometheusClient,
    PrometheusClientError,
)

class TestPrometheusClient(unittest.TestCase):

    def setUp(self):
        self.client = PrometheusClient()

    @patch("app.clients.prometheus_client.requests.get")
    def test_query_metric_success(self, mock_get):
        mock_response = Mock()
        mock_response.json.return_value = {
            "status": "success",
            "data": {
                "result": [
                    {
                        "metric": {
                            "__name__": "cpu_usage_percent",
                            "system_id": "3",
                        },
                        "value": [1234567890, "25.5"],
                    }
                ]
            },
        }

        mock_get.return_value = mock_response

        result = self.client.query_metric(
            "cpu_usage_percent", 3
        )

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["value"][1], "25.5")

        params = mock_get.call_args.kwargs["params"]
        self.assertEqual(
            params["query"],
            'cpu_usage_percent{system_id="3"}',
        )

    def test_query_metric_rejects_invalid_system_id(self):
        with self.assertRaises(ValueError):
            self.client.query_metric("cpu_usage_percent", 0)

    def test_query_metric_rejects_invalid_metric_name(self):
        with self.assertRaises(ValueError):
            self.client.query_metric("cpu_usage_percent or up", 3)

    def test_range_query_rejects_invalid_time_range(self):
        with self.assertRaises(ValueError):
            self.client.query_metric_range(
                "cpu_usage_percent",
                3,
                start=200,
                end=100,
            )

    @patch("app.clients.prometheus_client.requests.get")
    def test_connection_error(self, mock_get):
        mock_get.side_effect = requests.exceptions.ConnectionError()

        with self.assertRaises(PrometheusClientError):
            self.client.query_metric("cpu_usage_percent", 3)


if __name__ == "__main__":
    unittest.main()