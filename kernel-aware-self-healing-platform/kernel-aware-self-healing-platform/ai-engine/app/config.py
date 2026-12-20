import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Locate the ai-engine directory
AI_ENGINE_DIR = Path(__file__).resolve().parents[1]

# Load environment variables from ai-engine/.env
load_dotenv(AI_ENGINE_DIR / ".env")

@dataclass(frozen=True)
class Settings:
    """Application configuration."""

    ollama_base_url: str
    ollama_model: str
    ollama_timeout_seconds: float
    ollama_num_predict: int


def load_settings() -> Settings:
    """Load and validate application settings."""

    settings = Settings(
        ollama_base_url=os.getenv(
            "OLLAMA_BASE_URL",
            "http://localhost:11434"
        ).rstrip("/"),

        ollama_model=os.getenv(
            "OLLAMA_MODEL",
            "qwen2.5:1.5b"
        ),

        ollama_timeout_seconds=foat(
            os.getenv("OLLAMA_TIMEOUT_SECONDS", "128")
        ),

        ollama_num_predict=int(
            os.getenv("OLLAMA_NUM_PREDICT", "256")
        ),
    )

    if not settings.ollama_base_url:
        raise ValueError("OLLAMA_BASE_URL cannot be empty.")

    if not settings.ollama_model:
        raise ValueError("OLLAMA_MODEL cannot be empty.")

    if settings.ollama_timeout_seconds <= 0:
        raise ValueError("OLLAMA_TIMEOUT_SECONDS must be positive.")

    if settings.ollama_num_predict <= 0:
        raise ValueError("OLLAMA_NUM_PREDICT must be positive.")

    return settings

settings = load.settings()