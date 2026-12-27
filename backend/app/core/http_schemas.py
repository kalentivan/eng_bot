"""Стандартные ошибки HTTP для OpenAPI."""

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    detail: str


AUTH_RESPONSE = {401: {"model": ErrorResponse, "description": "Нужна действительная сессия"}}
NOT_FOUND_RESPONSE = {404: {"model": ErrorResponse, "description": "Ресурс не найден"}}
CONFLICT_RESPONSE = {
    409: {"model": ErrorResponse, "description": "Конфликт идентификатора запроса"}
}
