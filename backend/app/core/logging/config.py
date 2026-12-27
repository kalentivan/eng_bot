from __future__ import annotations

import json
import logging
import os
import re
import sys
import traceback
from datetime import UTC
from threading import Lock, local
from typing import Any

from loguru import logger

from .context import current_context

_config_lock = Lock()
_heartbeat_lock = Lock()
_configured_service: str | None = None
_configured_level = "INFO"
_intercept_local = local()

_HEALTH_COMPLETED_MESSAGE = "HTTP-запрос завершён"
_HEALTH_PATH_RE = re.compile(r"(?:/health|/ready)(?=\?|\s|$|\")")
_ACCESS_STATUS_RE = re.compile(r'"\s+(\d{3})(?:\s|$)')

_TELEGRAM_BOT_TOKEN_RE = re.compile(r"(https://api\.telegram\.org/bot)[^/\s]+", re.IGNORECASE)
_SENSITIVE_QUERY_RE = re.compile(
    r"([?&](?:token|api[_-]?key|access[_-]?token|key|secret|x-amz-signature|x-amz-credential|x-amz-security-token)=)[^&\s]+",
    re.IGNORECASE,
)


_SENSITIVE_KEYS = {
    "token",
    "authorization",
    "password",
    "secret",
    "secret_key",
    "access_key",
    "access_token",
    "session_secret",
    "telegram_bot_token",
    "init_data",
    "cookie",
    "api_key",
    "ai_api_key",
    "robokassa_password1",
    "robokassa_password2",
    "telegram_login_client_secret",
    "litellm_master_key",
    "llm_api_key",
    "stt_api_key",
    "credentials",
    "aws_secret_access_key",
    "aws_access_key_id",
    "s3_access_key",
    "s3_secret_key",
    "minio_root_password",
    "grafana_admin_password",
    "postgres_password",
    "database_url",
    "presigned_url",
}
_BEARER_RE = re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._~+/-]+=*")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
_BOT_TOKEN_RE = re.compile(r"\b\d{6,}:[A-Za-z0-9_-]{20,}\b")


def _redact_secrets(value: Any) -> Any:
    if isinstance(value, str):
        value = _TELEGRAM_BOT_TOKEN_RE.sub(r"\1***", value)
        value = _SENSITIVE_QUERY_RE.sub(r"\1***", value)
        value = _BEARER_RE.sub(r"\1***", value)
        value = _JWT_RE.sub("***", value)
        return _BOT_TOKEN_RE.sub("***", value)
    if isinstance(value, dict):
        return {
            key: "***"
            if str(key).lower().replace("-", "_") in _SENSITIVE_KEYS
            else _redact_secrets(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact_secrets(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_redact_secrets(item) for item in value)
    return value


class InterceptHandler(logging.Handler):
    """Перенаправляет стандартный logging в общий Loguru pipeline."""

    def emit(self, record: logging.LogRecord) -> None:
        # Стандартный logging иногда вызывается из callback/sink во время уже
        # активного Loguru emit. Повторный вход в Loguru запрещён и приводит к
        # "deadlock avoided". Вложенную запись безопасно пропускаем: исходная
        # ошибка уже находится в текущем log record.
        if getattr(_intercept_local, "active", False):
            return

        _intercept_local.active = True
        try:
            try:
                level: str | int = logger.level(record.levelname).name
            except ValueError:
                level = record.levelno
            logger.opt(depth=6, exception=record.exc_info).log(level, record.getMessage())
        finally:
            _intercept_local.active = False


def _patch_record(record: dict[str, Any]) -> None:
    for key, value in current_context().items():
        record["extra"].setdefault(key, value)
    if _configured_service:
        record["extra"].setdefault("service", _configured_service)
    record["message"] = _redact_secrets(record["message"])
    safe_extra = _redact_secrets(record["extra"])
    record["extra"].clear()
    record["extra"].update(safe_extra)


def _exception_text(record: dict[str, Any]) -> str | None:
    exception = record.get("exception")
    if exception is None:
        return None
    # Сообщения исключений ORM/валидации могут включать исходный SQL payload
    # или ввод пользователя. Сохраняем тип и стек без произвольного exc.value.
    try:
        frames = "".join(traceback.format_tb(exception.traceback))
        return f"{frames}{exception.type.__name__}" if exception.type else frames
    except Exception:
        return "Стек исключения недоступен"


def _health_log_mode() -> str:
    value = (os.getenv("HEALTH_LOG_MODE") or "off").strip().lower()
    return value if value in {"dot", "off", "full"} else "off"


def _health_path(record: dict[str, Any]) -> str | None:
    extra = record.get("extra") or {}
    for key in ("http_path", "path"):
        value = extra.get(key)
        if isinstance(value, str) and value in {"/health", "/ready"}:
            return value
    message = str(record.get("message") or "")
    match = _HEALTH_PATH_RE.search(message)
    return match.group(0) if match else None


def _status_code(record: dict[str, Any]) -> int | None:
    extra = record.get("extra") or {}
    raw = extra.get("status_code")

    if raw is not None:
        try:
            return int(raw)
        except TypeError, ValueError:
            return None

    message = str(record.get("message") or "")
    match = _ACCESS_STATUS_RE.search(message)

    if not match:
        return None

    return int(match.group(1))


def _write_heartbeat() -> None:
    with _heartbeat_lock:
        sys.stdout.write(".\n")
        sys.stdout.flush()


def _operational_filter(record: dict[str, Any]) -> bool:
    message = str(record.get("message") or "")

    mode = _health_log_mode()
    if mode == "full" or _health_path(record) is None:
        return True

    status = _status_code(record)

    if status is not None and status >= 400:
        return True

    if (
        mode == "dot"
        and message == _HEALTH_COMPLETED_MESSAGE
        and status is not None
        and 200 <= status < 400
    ):
        _write_heartbeat()

    return False


def _json_sink(message) -> None:
    record = message.record
    extra = dict(record["extra"])
    payload: dict[str, Any] = {
        "timestamp": record["time"].astimezone(UTC).isoformat(),
        "level": record["level"].name,
        "service": extra.pop("service", _configured_service or "unknown"),
        "logger": record["name"],
        "module": record["module"],
        "file": record["file"].name,
        "path": record["file"].path,
        "function": record["function"],
        "line": record["line"],
        "location": f"{record['file'].name}:{record['line']} · {record['function']}()",
        "process_id": record["process"].id,
        "process_name": record["process"].name,
        "thread_id": record["thread"].id,
        "thread_name": record["thread"].name,
        "message": _redact_secrets(record["message"]),
    }
    payload.update(
        {key: value for key, value in _redact_secrets(extra).items() if key not in payload}
    )
    exception = _exception_text(record)
    if exception:
        exc = record.get("exception")
        payload["exception_type"] = getattr(getattr(exc, "type", None), "__name__", None)
        payload["traceback"] = _redact_secrets(exception)
    sys.stdout.write(
        json.dumps(payload, ensure_ascii=False, default=str, separators=(",", ":")) + "\n"
    )
    sys.stdout.flush()


def _console_sink(message) -> None:
    record = message.record
    extra = dict(record["extra"])
    service = extra.pop("service", "unknown")
    line = f"{record['time']:YYYY-MM-DD HH:mm:ss.SSS} | {record['level'].name:<8} | {service} | {record['name']}:{record['line']} | {record['message']} | {extra}"
    exception = _exception_text(record)
    if exception:
        line += "\n" + exception
    sys.stdout.write(_redact_secrets(line) + "\n")
    sys.stdout.flush()


def configure_logging(
    service: str,
    *,
    level: str | None = None,
    log_format: str | None = None,
    health_log_mode: str | None = None,
) -> None:
    """Настраивает единый stdout logger тренажёра для текущего процесса."""
    global _configured_service, _configured_level

    with _config_lock:
        _configured_service = service
        if health_log_mode is not None:
            os.environ["HEALTH_LOG_MODE"] = health_log_mode
        level = (level or os.getenv("LOG_LEVEL") or "INFO").upper()
        _configured_level = level
        log_format = (
            log_format
            or os.getenv("LOG_FORMAT")
            or ("json" if os.getenv("IN_DOCKER", "").lower() in {"1", "true", "yes"} else "console")
        ).lower()

        logger.remove()
        logger.configure(patcher=_patch_record)

        if log_format == "json":
            logger.add(
                _json_sink,
                level=level,
                filter=_operational_filter,
                enqueue=False,
                backtrace=False,
                diagnose=False,
            )
        else:
            logger.add(
                _console_sink,
                level=level,
                filter=_operational_filter,
                diagnose=False,
                backtrace=False,
                enqueue=False,
            )

        logging.basicConfig(handlers=[InterceptHandler()], level=logging.WARNING, force=True)
        intercepted_levels = {
            "uvicorn": logging.INFO,
            "uvicorn.error": logging.INFO,
            # HTTP middleware уже пишет структурированные запросы; не дублируем их.
            "uvicorn.access": logging.WARNING,
            "fastapi": logging.INFO,
            # SQL-запросы не пишем в обычный лог.
            "sqlalchemy": logging.WARNING,
            "sqlalchemy.engine": logging.WARNING,
            "aiobotocore": logging.WARNING,
            "botocore": logging.WARNING,
            "boto3": logging.WARNING,
            "aiogram": logging.INFO,
        }
        for name, stdlib_level in intercepted_levels.items():
            target = logging.getLogger(name)
            target.handlers = [InterceptHandler()]
            target.setLevel(stdlib_level)
            target.propagate = False

        logger.bind(
            log_format=log_format,
            log_level=level,
            health_log_mode=_health_log_mode(),
        ).debug("Структурированное логирование настроено")
