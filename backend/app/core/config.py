from pathlib import Path
from urllib.parse import urlparse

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
    ai_provider: str = "disabled"
    ai_base_url: str = "https://api.openai.com/v1"
    ai_api_key: SecretStr = SecretStr("")
    ai_model: str = ""
    ai_daily_limit: int = Field(default=20, ge=1, le=500)
    ai_minute_limit: int = Field(default=6, ge=1, le=30)
    stt_enabled: bool = False
    stt_base_url: str = "https://api.openai.com/v1"
    stt_api_key: SecretStr = SecretStr("")
    stt_model: str = "whisper-1"
    tts_enabled: bool = False
    written_limit_seconds: int = Field(default=5, ge=1, le=60)
    log_level: str = "INFO"
    log_format: str = "console"
    health_log_mode: str = "off"
    s3_enabled: bool = False
    s3_endpoint_url: str = "http://localhost:9000"
    s3_bucket: str = "eng-materials"
    s3_access_key: SecretStr = SecretStr("")
    s3_secret_key: SecretStr = SecretStr("")
    s3_region: str = "us-east-1"

    @model_validator(mode="after")
    def validate_security(self):
        if self.dev_auth and self.app_env != "development":
            raise ValueError("DEV_AUTH требует APP_ENV=development")
        if len(self.session_secret.get_secret_value()) < 32:
            raise ValueError("SESSION_SECRET должен содержать не менее 32 символов")
        if self.ai_provider not in {"disabled", "demo", "compatible"}:
            raise ValueError("AI_PROVIDER: disabled, demo или compatible")
        if self.ai_provider == "compatible" and not (
            self.ai_api_key.get_secret_value() and self.ai_model
        ):
            raise ValueError("AI_API_KEY и AI_MODEL обязательны для внешнего провайдера")
        if self.stt_enabled and not self.stt_api_key.get_secret_value():
            raise ValueError("Для STT_ENABLED нужен STT_API_KEY")
        for value in (self.ai_base_url, self.stt_base_url):
            endpoint = urlparse(value)
            if (
                endpoint.scheme not in {"http", "https"}
                or not endpoint.hostname
                or endpoint.username
                or endpoint.password
                or endpoint.query
                or endpoint.fragment
            ):
                raise ValueError("Некорректный URL провайдера")
        if self.s3_enabled and not (
            self.s3_access_key.get_secret_value() and self.s3_secret_key.get_secret_value()
        ):
            raise ValueError("Для S3_ENABLED нужны S3_ACCESS_KEY и S3_SECRET_KEY")
        if self.s3_enabled:
            endpoint = urlparse(self.s3_endpoint_url)
            if (
                endpoint.scheme not in {"http", "https"}
                or not endpoint.hostname
                or endpoint.username
                or endpoint.password
                or endpoint.query
                or endpoint.fragment
            ):
                raise ValueError("S3_ENDPOINT_URL должен быть HTTP(S) URL без учётных данных")
        if self.health_log_mode not in {"off", "dot", "full"}:
            raise ValueError("HEALTH_LOG_MODE: off, dot или full")
        if self.log_level.upper() not in {
            "TRACE",
            "DEBUG",
            "INFO",
            "SUCCESS",
            "WARNING",
            "ERROR",
            "CRITICAL",
        }:
            raise ValueError("Неизвестный LOG_LEVEL")
        if self.log_format not in {"json", "console"}:
            raise ValueError("LOG_FORMAT: json или console")
        return self
