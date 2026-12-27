"""Интерфейс будущих TTS/STT, без сетевых вызовов в базовом MVP."""

from typing import Protocol


class SpeechProvider(Protocol):
    async def synthesize(self, text: str, *, language: str) -> bytes: ...
    async def transcribe(self, audio: bytes, *, language: str) -> str: ...
