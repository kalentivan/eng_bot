"""Локальная диктовка Vosk: аудио не отправляется за пределы приложения."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from backend.app.core.logging import logger

SAMPLE_RATE = 16000
MAX_SECONDS = 11
FORMATS = {"audio/webm": "matroska", "audio/ogg": "ogg", "audio/mp4": "mov", "audio/wav": "wav"}


class LocalSTTProvider:
    def __init__(self, model_path: Path):
        self.model_path = model_path
        self._model = None
        # Один CPU-воркер и одна активная запись: ограничиваем расход памяти на модель.
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vosk")
        self._active: asyncio.Future | None = None
        self._busy = False

    def close(self):
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _recognize(self, pcm: bytes) -> str:
        from vosk import KaldiRecognizer, Model, SetLogLevel

        if self._model is None:
            if not self.model_path.is_dir():
                raise RuntimeError("Локальная модель Vosk не установлена")
            SetLogLevel(-1)
            self._model = Model(str(self.model_path))
            logger.info("Локальная модель распознавания загружена")
        recognizer = KaldiRecognizer(self._model, SAMPLE_RATE)
        parts = []
        for offset in range(0, len(pcm), 8000):
            if recognizer.AcceptWaveform(pcm[offset : offset + 8000]):
                parts.append(json.loads(recognizer.Result()).get("text", ""))
        parts.append(json.loads(recognizer.FinalResult()).get("text", ""))
        return " ".join(part for part in parts if part).strip()

    async def transcribe(self, audio: bytes, *, language: str, mime: str) -> str:
        if language != "ru" or mime not in FORMATS:
            raise ValueError("Неподдерживаемый язык или формат записи")
        if not audio or len(audio) > 3 * 1024 * 1024:
            raise ValueError("Недопустимый размер записи")
        if self._busy or (self._active is not None and not self._active.done()):
            raise RuntimeError("Распознаватель занят, повторите позже")
        self._busy = True
        try:
            pcm = await self._decode(audio, mime)
            loop = asyncio.get_running_loop()
            self._active = loop.run_in_executor(self._executor, self._recognize, pcm)
            # Отмена HTTP-запроса не освобождает CPU-слот до завершения распознавания.
            text = await asyncio.shield(self._active)
            if not text:
                raise ValueError("Речь не распознана")
            return text[:2000]
        finally:
            self._busy = False

    async def _decode(self, audio: bytes, mime: str) -> bytes:
        # Принудительный формат, без сети и доступа к произвольным файлам.
        # Ограничиваем выход на случай намеренно длинного сжатого аудио.
        process = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-protocol_whitelist",
            "pipe",
            "-threads",
            "1",
            "-f",
            FORMATS[mime],
            "-i",
            "pipe:0",
            "-vn",
            "-t",
            str(MAX_SECONDS),
            "-ac",
            "1",
            "-ar",
            str(SAMPLE_RATE),
            "-f",
            "s16le",
            "pipe:1",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            async with asyncio.timeout(8):
                pcm, _ = await process.communicate(audio)
            if process.returncode or not pcm:
                raise ValueError("Не удалось декодировать запись")
            if len(pcm) >= MAX_SECONDS * SAMPLE_RATE * 2:
                raise ValueError("Запись слишком длинная")
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        return pcm
