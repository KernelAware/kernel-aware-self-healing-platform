from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    prometheus_url: str = "http://localhost:9090"
    prometheus_timeout: int = 10

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
