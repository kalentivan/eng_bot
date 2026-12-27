"""Синхронный по смыслу, асинхронный по I/O шлюз к одному алиасу LiteLLM."""

import asyncio

import aiohttp

from backend.app.core.logging import logger


class LLMError(RuntimeError):
    """Ошибка шлюза без тела ответа и пользовательского ввода в сообщении."""


class LLMService:
    alias = "eng-chat"
    max_attempts = 3

    def __init__(self, base_url: str, api_key: str, upstream_model: str, *, timeout: float = 15):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.version = f"litellm-v1:{upstream_model}"
        self.timeout = timeout
        self._slots = asyncio.Semaphore(3)

    async def complete(self, instruction: str, content: str, *, max_tokens: int) -> str:
        payload = {
            "model": self.alias,
            "messages": [
                {"role": "system", "content": instruction},
                {"role": "user", "content": content},
            ],
            "max_tokens": max_tokens,
            "stream": False,
        }
        async with (
            self._slots,
            aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=self.timeout),
                headers={"Authorization": f"Bearer {self.api_key}"},
            ) as client,
        ):
            for attempt in range(1, self.max_attempts + 1):
                status = None
                try:
                    async with client.post(
                        f"{self.base_url}/chat/completions",
                        json=payload,
                        allow_redirects=False,
                    ) as response:
                        status = response.status
                        if status != 200:
                            # Ошибку авторизации или конфигурации повтор не исправит.
                            if status not in {408, 429} and not 500 <= status < 600:
                                raise LLMError(f"LiteLLM: HTTP {status}")
                            raise aiohttp.ClientResponseError(
                                response.request_info, response.history, status=status
                            )
                        result = await response.json()
                    answer = result["choices"][0]["message"]["content"]
                    if not isinstance(answer, str) or not answer.strip():
                        raise ValueError("Пустой ответ")
                    logger.bind(model=self.alias, attempt=attempt).info("LLM-запрос завершён")
                    return answer.strip()
                except LLMError:
                    logger.bind(model=self.alias, attempt=attempt, status=status).warning(
                        "LLM: ошибка конфигурации или запроса"
                    )
                    raise
                except (
                    aiohttp.ClientError,
                    TimeoutError,
                    ValueError,
                    KeyError,
                    IndexError,
                    TypeError,
                ) as exc:
                    logger.bind(
                        model=self.alias,
                        attempt=attempt,
                        status=status,
                        error_type=type(exc).__name__,
                    ).warning("LLM: неудачная попытка")
                    if attempt == self.max_attempts:
                        raise LLMError("LiteLLM не ответил после трёх попыток") from exc
                    await asyncio.sleep(0.5 * attempt)
        raise LLMError("Запрос LLM не завершён")
