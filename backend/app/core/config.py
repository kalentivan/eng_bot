from pathlib import Path
from urllib.parse import urlparse

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Compose и uv загружают файлы окружения явно; тесты не читают локальные секреты.
    model_config = SettingsConfigDict(extra="ignore")
    app_env: str = "production"
    dev_auth: bool = False
    database_url: str = "postgresql+asyncpg://eng:eng@localhost:5432/eng"
    session_secret: SecretStr = SecretStr("")
    telegram_bot_token: SecretStr = SecretStr("")
    telegram_auth_max_age: int = Field(default=300, ge=30, le=3600)
    session_ttl: int = Field(default=3600, ge=60, le=86400)
    webapp_url: str = ""
    billing_enabled: bool = False
    billing_test_mode: bool = False
    billing_web_origin: str = ""
    telegram_login_client_id: str = ""
    telegram_login_client_secret: SecretStr = SecretStr("")
    robokassa_merchant_login: str = ""
    robokassa_password1: SecretStr = SecretStr("")
    robokassa_password2: SecretStr = SecretStr("")
    content_dir: Path = Path(__file__).resolve().parents[3] / "content"
    cors_origins: list[str] = []
    ai_provider: str = "disabled"
    litellm_base_url: str = "http://localhost:4000/v1"
    litellm_master_key: SecretStr = SecretStr("")
    llm_model: str = "openrouter/google/gemini-2.5-flash-lite"
    ai_daily_limit: int = Field(default=20, ge=1, le=500)
    ai_minute_limit: int = Field(default=6, ge=1, le=30)
    stt_enabled: bool = False
    stt_model_path: Path = Path("models/vosk-model-small-ru-0.22")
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
        if self.billing_test_mode and self.app_env != "development":
            raise ValueError("Тестовая оплата доступна только в development")
        if self.billing_web_origin:
            origin = urlparse(self.billing_web_origin)
            if (
                origin.scheme != "https"
                or not origin.hostname
                or origin.username
                or origin.password
                or origin.path
                or origin.query
                or origin.fragment
            ):
                raise ValueError("BILLING_WEB_ORIGIN должен быть HTTPS origin без пути")
            mini = urlparse(self.webapp_url)
            if mini.netloc and origin.netloc == mini.netloc:
                raise ValueError(
                    "Для рублёвого сайта требуется отдельный origin от Telegram Mini App"
                )
        merchant_fields = (
            self.robokassa_merchant_login,
            self.robokassa_password1.get_secret_value(),
            self.robokassa_password2.get_secret_value(),
        )
        if any(merchant_fields) and not all(merchant_fields):
            raise ValueError("Настройте логин и оба пароля Robokassa")
        if (
            self.billing_enabled
            and not self.dev_auth
            and not (
                self.billing_web_origin
                and self.telegram_login_client_id.isdigit()
                and self.telegram_login_client_secret.get_secret_value()
                and all(merchant_fields)
            )
        ):
            raise ValueError(
                "Для включения подписок настройте внешний сайт, Telegram Login и Robokassa"
            )
        if self.ai_provider not in {"disabled", "demo", "litellm"}:
            raise ValueError("AI_PROVIDER: disabled, demo или litellm")
        if self.ai_provider == "litellm" and not (
            self.litellm_master_key.get_secret_value() and self.llm_model
        ):
            raise ValueError("Для LiteLLM обязательны LITELLM_MASTER_KEY и LLM_MODEL")
        for value in (self.litellm_base_url,):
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
