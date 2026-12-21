"""Configuration lue depuis l'environnement. Aucun secret n'est écrit en dur."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str = ""
    openai_base_url: str | None = None
    openai_model: str = "gpt-4o-mini"

    tavily_api_key: str = ""
    weather_api_key: str = ""

    demo_offline: bool = False
    agent_max_steps: int = 6
    http_timeout_seconds: float = 12.0

    sqlite_path: str = "data/copilote.db"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""

    google_client_id: str = ""
    google_client_secret: str = ""
    google_refresh_token: str = ""
    google_calendar_id: str = "primary"
    timezone: str = "Africa/Porto-Novo"

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def mode(self) -> str:
        return "offline" if self.demo_offline else "live"


settings = Settings()
