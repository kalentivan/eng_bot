"""Повторно использует озвучку публичного учебного контента через S3."""

import asyncio
import hashlib
from collections import OrderedDict

from backend.app.core.logging import logger


class TTSService:
    def __init__(self, provider, storage=None):
        self.provider = provider
        self.storage = storage
        self.cache: OrderedDict[str, bytes] = OrderedDict()
        self.lock = asyncio.Lock()

    async def audio(self, text: str, language: str) -> bytes:
        content = text.strip()
        digest = hashlib.sha256(
            f"{self.provider.version}:{language}:{content}".encode()
        ).hexdigest()
        key = f"tts/{self.provider.version}/{language}/{digest}.wav"
        # Один локальный процесс озвучки предотвращает одновременное создание
        # одинаковых объектов и ограничивает CPU. В S3 остаётся общий кеш.
        async with self.lock:
            if self.storage is not None and await self.storage.file_exists(key):
                return await self.storage.read_file(key)
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
            data = await self.provider.synthesize(content, language=language)
            if self.storage is not None:
                await self.storage.save_file(key, data, content_type="audio/wav")
            else:
                self.cache[key] = data
                if len(self.cache) > 64:
                    self.cache.popitem(last=False)
            logger.bind(language=language, cache_key=digest, audio_bytes=len(data)).info(
                "Учебная озвучка создана"
            )
            return data
