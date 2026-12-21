from typing import Any

import requests

from app.config import settings

class OllamaClientError(Exception):
    """Raised when communication with Ollama fails."""

class OllamaClient:
    """Client responsible for communicating with Ollama API."""

    def __init__(self):
        self.base_url = settings.ollama_base_url
        self.model = settings.ollama_model
        self.timeout = settings.ollama_timeout_seonds
        self.num_predict = settings.ollama_num_predict

    def chat(
            self,
            messages: list[dict[str, str]]
    ) -> dict[str, Any]:
        """
        Send chat messages to Ollama and return its response.

        The complete response is returned so that future tool calls and
        response metadata are not discarded.
        """

        if not messages:
            raise ValueError("At least one message must be required.")

        for index, message in enumerate(messages):
            if not message.get("role") or not isinstance(
                message.get("role"), str
            ):
                raise ValueError(
                    f"Invalid message at index {index}."
                    "Each message must needs a role and string content."
                )

            url = f"{self.base_url}/api/chat"

            payload = {
                "model": self.model,
                "messages": message,
                "stream": False,
                "Option": {
                    "temperature": 0.2,
                    "num_predict": self.num_predict
                }
            }

            try:
                response = requests.post(
                    url,
                    json=payload,
                    timeout=self.timeout
                )

                response.raise_for_status()

            except requests.exceptions.Timeout as exc:
                raise OllamaClientError(
                    f"Ollama request timed out after {self.timeout} seconds."
                ) from exc

            except requests.exceptions.ConnectionError as exc:
                raise OllamaClientError(
                    f"Cannot connect to Ollama at {self.base_url}."
                    "Check whether Ollama is running."
                ) from exc

            except requests.exceptions.RequestException as exc:
                raise OllamaClientError(
                    f"Ollama HTTP request failed: {exc}"
                ) from exc

            try:
                result = response.json()

            except ValueError as exc:
                raise OllamaClientError(
                    "Ollama response does not contain a valid messages."
                )

            if not isinstance(result.get("messages"), dict):
                raise OllamaClientError(
                    "Ollama response does not contain a valid message."
                )

            return result