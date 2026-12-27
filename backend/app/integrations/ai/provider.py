"""Контракт будущего ИИ-провайдера; в MVP генерация отключена."""

from typing import Protocol


class MnemonicProvider(Protocol):
    async def suggest(self, *, word: str, translation: str) -> str: ...


class FakeMnemonicProvider:
    async def suggest(self, *, word: str, translation: str) -> str:
        return f"Представьте ситуацию, где вы используете слово {word} ({translation})."
