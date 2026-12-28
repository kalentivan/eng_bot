"""Сквозная проверка S3-клиента на выделенном тестовом бакете."""

import asyncio
import io
import json
import os
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from uuid import uuid4

from backend.app.core.config import Settings
from backend.app.core.logging import configure_logging
from backend.app.integrations.s3 import S3
from backend.app.integrations.s3.curriculum import publish_curriculum
from backend.app.integrations.speech.provider import EspeakProvider
from backend.app.integrations.speech.service import TTSService


async def main():
    settings = Settings()
    if not settings.s3_enabled:
        raise RuntimeError("Для проверки нужен S3_ENABLED=true")
    configure_logging("s3-smoke", log_format="json")
    async with S3(settings) as storage:
        # Только для локального эмулятора, в Compose бакет создаёт minio-init.
        if os.getenv("S3_SMOKE_CREATE_BUCKET") == "true":
            await (await storage._get_client()).create_bucket(Bucket=storage.bucket)
        await storage.check_bucket()
        prefix = f"smoke/{uuid4()}"
        key, file_key = f"{prefix}/object", f"{prefix}/file"
        try:
            assert not await storage.file_exists(key)
            await storage.save_file(key, b"abcdef")
            assert await storage.read_file(key) == b"abcdef"
            assert await storage.get_file_size(key) == 6
            assert b"".join([part async for part in storage.stream_file(key, 2)]) == b"abcdef"
            with TemporaryDirectory() as directory:
                source = Path(directory) / "input"
                source.write_bytes(b"input")
                await storage.upload_path(file_key, source)
                output = await storage.download_to_path(file_key, Path(directory) / "output")
                assert output.read_bytes() == b"input"
            signed_url = await storage.generate_presigned_url(key)
            assert (
                await asyncio.to_thread(lambda: urlopen(signed_url, timeout=5).read()) == b"abcdef"
            )
            version = await publish_curriculum(storage, settings.content_dir)
            assert version == await publish_curriculum(storage, settings.content_dir)
            manifest = json.loads(await storage.read_file("curriculum/current.json"))
            assert manifest["version"] == version
            for object_key in manifest["files"].values():
                assert await storage.file_exists(object_key)
        finally:
            await storage.delete_file(key)
            await storage.delete_file(file_key)
        assert not await storage.file_exists(key)
        if os.getenv("S3_SMOKE_TTS") == "true":
            tts = TTSService(EspeakProvider(), storage)
            for language, text in (("ru", "Я готов"), ("en", "I am ready")):
                data = await tts.audio(text, language)
                with wave.open(io.BytesIO(data), "rb") as wav:
                    assert wav.getnframes() > 0
                assert await tts.audio(text, language) == data


if __name__ == "__main__":
    asyncio.run(main())
