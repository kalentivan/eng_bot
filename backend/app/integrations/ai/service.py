import asyncio
import hashlib
from datetime import UTC, datetime
from uuid import uuid4

from backend.app.core.errors import Conflict, NotFound, ProviderUnavailable
from backend.app.core.logging import logger
from backend.app.integrations.ai.models import Generation
from backend.app.integrations.ai.repository import GenerationFilter
from backend.app.integrations.ai.svg import sanitize_svg


class MnemonicService:
    def __init__(self, repo, vocabulary, provider, daily_limit=20, minute_limit=6):
        self.repo = repo
        self.vocabulary = vocabulary
        self.provider = provider
        self.daily_limit = daily_limit
        self.minute_limit = minute_limit
        self.lock = asyncio.Lock()

    async def history(self, user_id, word_id):
        await self.vocabulary.get(word_id)
        rows = [
            item
            async for item in self.repo.get_items(
                GenerationFilter(
                    user_id=user_id, word_id=word_id, kind="suggestion", status="completed"
                )
            )
        ]
        return sorted(rows, key=lambda i: i.created_at, reverse=True)

    async def _reserve(self, user_id, word_id, request_id, kind, description):
        return await self.repo.reserve(
            Generation(
                id=uuid4(),
                user_id=user_id,
                word_id=word_id,
                request_id=request_id,
                kind=kind,
                input_hash=hashlib.sha256(description.encode()).hexdigest(),
                created_at=datetime.now(UTC),
            ),
            self.daily_limit,
            self.minute_limit,
        )

    async def generate(self, user_id, word_id, request_id, kind, description="", regenerate=False):
        if self.provider is None:
            raise ProviderUnavailable("Генерация пока недоступна")
        word = await self.vocabulary.get(word_id)
        description = " ".join(description.split())
        # Один процесс API; блокировка БД дополнительно защищает квоту между процессами.
        async with self.lock:
            item, new = await self._reserve(
                user_id, word_id, request_id, kind, f"{description}:{regenerate}"
            )
            if not new:
                if item.status == "completed":
                    return item
                raise Conflict("Предыдущий запрос не завершён успешно. Создайте новый.")
            try:
                history = await self.history(user_id, word_id)
                if kind == "suggestion" or not description:
                    description = (
                        await asyncio.wait_for(
                            self.provider.suggest(
                                word=word.english, translation=word.russian, variant=len(history)
                            ),
                            20,
                        )
                    ).strip()[:2000]
                    if not description:
                        raise ValueError("Пустая ассоциация")
                if kind == "suggestion":
                    return await self.repo.finish(item, text=description)
                key = hashlib.sha256(
                    f"{user_id}:{self.provider.version}:{description}".encode()
                ).hexdigest()
                # Только персональный кеш; чужие описания недоступны.
                matches = []
                async for entry in self.repo.get_items(
                    GenerationFilter(
                        user_id=user_id, kind="image", status="completed", cache_key=key
                    )
                ):
                    matches.append(entry)
                cached = (
                    max(matches, key=lambda row: row.created_at)
                    if matches and not regenerate
                    else None
                )
                svg = (
                    cached.svg
                    if cached
                    else sanitize_svg(
                        await asyncio.wait_for(
                            self.provider.image(
                                description=description, variant=len(matches) if regenerate else 0
                            ),
                            20,
                        )
                    )
                )
                if not svg:
                    raise ValueError("Пустая иллюстрация")
                result = await self.repo.finish(item, text=description, svg=svg, cache_key=key)
                logger.bind(user_id=user_id, word_id=word_id, image_id=result.id).info(
                    "Иллюстрация сохранена"
                )
                return result
            except Exception as exc:
                await self.repo.fail(item)
                logger.bind(
                    user_id=user_id, word_id=word_id, error_type=type(exc).__name__
                ).warning("Генерация не удалась")
                raise ProviderUnavailable(
                    "Не удалось создать результат. Предыдущий образ сохранён."
                ) from exc

    async def image(self, user_id, image_id):
        item = await self.repo.get_item(
            GenerationFilter(id=image_id, user_id=user_id, kind="image", status="completed")
        )
        if item is None or not item.svg:
            raise NotFound("Иллюстрация не найдена")
        return item.svg

    async def transcribe(self, user_id, request_id, provider, audio, mime):
        if provider is None:
            raise ProviderUnavailable("Диктовка пока недоступна")
        item, new = await self._reserve(
            user_id, None, request_id, "stt", hashlib.sha256(audio).hexdigest()
        )
        if not new:
            raise Conflict("Запишите или отправьте звук повторно с новым идентификатором")
        try:
            text = await asyncio.wait_for(provider.transcribe(audio, language="ru", mime=mime), 25)
            # Транскрипт возвращается только клиенту; личная ассоциация не сохраняется.
            await self.repo.finish(item)
            return text[:2000]
        except Exception as exc:
            await self.repo.fail(item)
            raise ProviderUnavailable(
                "Не удалось распознать речь. Попробуйте ручной ввод."
            ) from exc
