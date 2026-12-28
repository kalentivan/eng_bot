"""Локальный деморежим и адаптер к общему LLM-сервису."""

from html import escape
from typing import Protocol

from backend.app.integrations.llm.service import LLMService


class MnemonicProvider(Protocol):
    version: str

    async def suggest(self, *, word: str, translation: str, variant: int) -> str: ...
    async def image(self, *, description: str, variant: int = 0) -> str: ...


class FakeMnemonicProvider:
    version = "demo-v1"

    async def suggest(self, *, word: str, translation: str, variant: int = 0) -> str:
        examples = [
            f"Представьте яркую карточку «{word}» рядом с образом «{translation}».",
            f"Вообразите, что вы встречаете «{translation}» и произносите «{word}» вслух.",
            f"Свяжите звук «{word}» с короткой смешной историей про «{translation}».",
            f"Представьте дверь с надписью «{word}», за которой находится «{translation}».",
        ]
        return examples[variant % len(examples)]

    async def image(self, *, description: str, variant: int = 0) -> str:
        # Демопровайдер делает безопасную карточку по введённому тексту,
        # а не выдаёт её за семантическую нейросетевую иллюстрацию.
        words = description.split()
        lines: list[str] = []
        line = ""
        for word in words:
            if len(line) + len(word) > 30 and line:
                lines.append(line)
                line = ""
            line += (" " if line else "") + word[:30]
            if len(lines) >= 5:
                break
        if line and len(lines) < 6:
            lines.append(line)
        labels = "".join(
            f'<text x="24" y="{80 + i * 24}" font-size="16" fill="#173f35">{escape(item)}</text>'
            for i, item in enumerate(lines)
        )
        color = ["#b3d56d", "#f0b37e", "#93c5fd", "#c4a7e7"][variant % 4]
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 245"><rect width="360" height="245" rx="18" fill="#e2efc9"/><circle cx="305" cy="48" r="30" fill="{color}"/><rect x="14" y="51" width="332" height="181" rx="14" fill="#ffffff"/>{labels}</svg>'


class LiteLLMMnemonicProvider:
    def __init__(self, llm: LLMService):
        self.llm = llm
        self.version = llm.version

    async def _chat(self, instruction: str, content: str, tokens: int) -> str:
        return await self.llm.complete(instruction, content, max_tokens=tokens)

    async def suggest(self, *, word: str, translation: str, variant: int = 0) -> str:
        return (
            await self._chat(
                "Предложи короткую запоминающуюся мнемоническую ассоциацию на русском. Только текст, без разметки.",
                f"Слово: {word}. Перевод: {translation}. Номер варианта: {variant}.",
                240,
            )
        )[:2000]

    async def image(self, *, description: str, variant: int = 0) -> str:
        answer = await self._chat(
            "Создай компактную смысловую SVG-иллюстрацию по описанию. Верни только SVG с viewBox, без скриптов, событий, ссылок, стилей, внешних ресурсов и foreignObject. Только геометрия, paths и текст, не более 100 элементов.",
            f"Описание: {description}. Вариант композиции: {variant}.",
            1800,
        )
        if answer.startswith("```") and "\n" in answer:
            answer = answer.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        return answer
