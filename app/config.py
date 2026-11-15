from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Smart Logistics & Pharma Cold-Chain AI Agent"
    database_url: str = "sqlite:///./data/logistics.db"
    log_level: str = "INFO"
    alert_poll_seconds: int = 5
    alert_max_attempts: int = 5

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def database_path(self) -> Path | None:
        prefix = "sqlite:///"
        if self.database_url.startswith(prefix):
            raw_path = self.database_url[len(prefix):]
            if raw_path == ":memory:":
                return None
            return Path(raw_path)
        return None


settings = Settings()
if settings.database_path:
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
