from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: str = "production"
    dev_auth: bool = False
    database_url: str = "postgresql+asyncpg://eng:eng@localhost:5432/eng"
    session_secret: SecretStr = SecretStr("")
    telegram_bot_token: SecretStr = SecretStr("")
    telegram_auth_max_age: int = Field(default=300, ge=30, le=3600)
    session_ttl: int = Field(default=3600, ge=60, le=86400)
    webapp_url: str = ""
    content_dir: Path = Path(__file__).resolve().parents[3] / "content"
    cors_origins: list[str] = []

    @model_validator(mode="after")
    def validate_security(self):
        if self.dev_auth and self.app_env != "development":
            raise ValueError("DEV_AUTH требует APP_ENV=development")
        if len(self.session_secret.get_secret_value()) < 32:
            raise ValueError("SESSION_SECRET должен содержать не менее 32 символов")
        return self
