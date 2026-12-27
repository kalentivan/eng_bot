"""Адаптация публичных операций ABIE: bind, контекст, время выполнения."""

from functools import wraps
from inspect import signature
from time import perf_counter
from typing import Any

from loguru import logger

from backend.app.core.errors import Conflict, NotFound

from .context import BUSINESS_FIELDS, context_from_object, log_context


def logged_operation(name: str | None = None):
    def decorator(function):
        operation = name or f"{function.__module__}.{function.__qualname__}"
        function_signature = signature(function)

        @wraps(function)
        async def wrapper(*args: Any, **kwargs: Any):
            values = {}
            bound_arguments = function_signature.bind(*args, **kwargs).arguments
            for key, value in bound_arguments.items():
                if key in BUSINESS_FIELDS:
                    values[key] = value
                elif key != "self":
                    values.update(context_from_object(value))
            started = perf_counter()
            with log_context(**values):
                bound = logger.bind(
                    diagnostic_area="service_operation", event="operation", operation=operation
                )
                bound.debug("Операция сервиса начата")
                try:
                    result = await function(*args, **kwargs)
                except Conflict, NotFound:
                    bound.debug("Операция отклонена по бизнес-правилу")
                    raise
                except Exception:
                    bound.bind(duration_ms=round((perf_counter() - started) * 1000, 3)).exception(
                        "Операция завершилась ошибкой"
                    )
                    raise
                bound.bind(duration_ms=round((perf_counter() - started) * 1000, 3)).debug(
                    "Операция завершена"
                )
                return result

        return wrapper

    return decorator
