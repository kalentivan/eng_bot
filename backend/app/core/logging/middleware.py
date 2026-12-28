"""Корреляция HTTP-запросов без записи заголовков, query string или тела."""

from time import perf_counter
from uuid import uuid7

from loguru import logger

from .context import log_context


class RequestLoggingMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        trace_id = str(uuid7())
        started = perf_counter()
        status = 500

        async def traced_send(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [
                    *message.get("headers", []),
                    (b"x-trace-id", trace_id.encode()),
                ]
            await send(message)

        with log_context(trace_id=trace_id):
            log = logger.bind(diagnostic_area="http", event="http_request", method=scope["method"])
            try:
                await self.app(scope, receive, traced_send)
            except Exception:
                # Не логируем содержимое запроса/ответа.
                log.bind(duration_ms=round((perf_counter() - started) * 1000, 3)).exception(
                    "Необработанная ошибка HTTP"
                )
                raise
            finally:
                route = scope.get("route")
                path = getattr(route, "path", "unknown")
                if scope["path"] in {"/health", "/ready"}:
                    path = scope["path"]
                bound = log.bind(
                    http_path=path,
                    status_code=status,
                    duration_ms=round((perf_counter() - started) * 1000, 3),
                )
                bound.log("WARNING" if status >= 400 else "INFO", "HTTP-запрос завершён")
