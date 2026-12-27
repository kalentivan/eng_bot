"""Интерфейсы голосовых провайдеров и локальная озвучка без внешних ключей."""

import asyncio
from typing import Protocol

import aiohttp


class TTSProvider(Protocol):
    version: str

    async def synthesize(self, text: str, *, language: str) -> bytes: ...


class STTProvider(Protocol):
    async def transcribe(self, audio: bytes, *, language: str, mime: str) -> str: ...


class EspeakProvider:
    # Версию кеша меняем при обновлении голосового движка или настроек.
    version = "espeak-ng-v1"

    async def synthesize(self, text: str, *, language: str) -> bytes:
        voice = {"ru": "ru", "en": "en-us"}[language]
        process = await asyncio.create_subprocess_exec(
            "espeak-ng",
            "--stdin",
            "--stdout",
            "-v",
            voice,
            "-s",
            "145",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            async with asyncio.timeout(10):
                data, _ = await process.communicate(text.encode("utf-8"))
            if process.returncode or not data.startswith(b"RIFF"):
                raise RuntimeError("Озвучка не создана")
            # Для вывода в stdout eSpeak может записывать неопределённые размеры
            # RIFF/data; нормализуем их для браузерного проигрывателя.
            if len(data) >= 44 and data[36:40] == b"data":
                data = (
                    data[:4]
                    + (len(data) - 8).to_bytes(4, "little")
                    + data[8:40]
                    + (len(data) - 44).to_bytes(4, "little")
                    + data[44:]
                )
            return data
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()


class CompatibleSTTProvider:
    def __init__(self, base_url, api_key, model):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    async def transcribe(self, audio: bytes, *, language: str, mime: str) -> str:
        form = aiohttp.FormData()
        form.add_field("model", self.model)
        form.add_field("language", language)
        ext = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/wav": "wav"}[
            mime
        ]
        form.add_field("file", audio, filename=f"recording.{ext}", content_type=mime)
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=25),
            headers={"Authorization": f"Bearer {self.api_key}"},
        ) as client:
            async with client.post(
                f"{self.base_url}/audio/transcriptions", data=form, allow_redirects=False
            ) as response:
                response.raise_for_status()
                result = await response.json()
        text = result["text"]
        if not isinstance(text, str):
            raise ValueError("Некорректный результат распознавания")
        return text.strip()
