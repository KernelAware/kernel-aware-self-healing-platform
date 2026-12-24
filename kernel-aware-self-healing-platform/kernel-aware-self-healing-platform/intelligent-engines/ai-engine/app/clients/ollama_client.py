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
        self.timeout = settings.ollama_timeout_seconds
        self.num_predict = settings.ollama_num_predict

    def chat(
        self,
        messages: list[dict[str, str]]
    ) -> dict[str, Any]:
        """
        Send chat messages to Ollama and return its response.
        """

        if not messages:
            raise ValueError("At least one message is required.")

        for index, message in enumerate(messages):

            if not isinstance(message, dict):
                raise ValueError(
                    f"Invalid message at index {index}."
                )

            if (
                not isinstance(message.get("role"), str)
                or not message.get("role")
                or not isinstance(message.get("content"), str)
            ):
                raise ValueError(
                    f"Invalid message at index {index}. "
                    "Each message requires a role and string content."
                )

        url = f"{self.base_url}/api/chat"

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0.1,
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
                f"Cannot connect to Ollama at {self.base_url}. "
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
                "Ollama response does not contain valid JSON."
            ) from exc

        if not isinstance(result, dict):
            raise OllamaClientError(
                "Ollama returned an invalid response."
            )

        if not isinstance(result.get("message"), dict):
            raise OllamaClientError(
                "Ollama response does not contain a valid message."
            )

        if not isinstance(result["message"].get("content"), str):
            raise OllamaClientError(
                "Ollama response does not contain valid message content."
            )

        return result