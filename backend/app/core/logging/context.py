from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any
from uuid import uuid7

_EMPTY_CONTEXT: dict[str, Any] = {}

_context: ContextVar[dict[str, Any]] = ContextVar("eng_logging_context", default=_EMPTY_CONTEXT)
BUSINESS_FIELDS = (
    "trace_id",
    "user_id",
    "course_id",
    "lesson_id",
    "word_id",
    "exercise_id",
    "session_id",
    "request_id",
)


def _normalize(values: dict[str, Any]) -> dict[str, Any]:
    return {
        key: str(value)
        for key, value in values.items()
        if key in BUSINESS_FIELDS and value is not None and value != ""
    }


def current_context() -> dict[str, Any]:
    """Возвращает копию контекста текущей async-задачи."""
    return dict(_context.get() or {})


@contextmanager
def log_context(**values: Any) -> Iterator[dict[str, Any]]:
    """Изолированно расширяет structured logging context."""
    token = _context.set(current_context() | _normalize(values))
    try:
        yield current_context()
    finally:
        _context.reset(token)


def ensure_trace_id() -> str:
    """Возвращает текущий trace_id либо создаёт новый."""
    context = current_context()
    if context.get("trace_id"):
        return str(context["trace_id"])
    trace_id = str(uuid7())
    _context.set(context | {"trace_id": trace_id})
    return trace_id


def context_from_object(value: Any) -> dict[str, Any]:
    """Извлекает только разрешённые идентификаторы; не содержимое запроса."""
    if value is None:
        return {}
    return _normalize(
        {
            key: value.get(key) if isinstance(value, dict) else getattr(value, key, None)
            for key in BUSINESS_FIELDS
        }
    )
