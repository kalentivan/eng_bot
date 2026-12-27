"""Локальный деморежим и серверный OpenAI-совместимый адаптер."""

from html import escape
from typing import Protocol

import aiohttp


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


class CompatibleMnemonicProvider:
    def __init__(self, base_url: str, api_key: str, model: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.version = f"compatible-v1:{model}"

    async def _chat(self, instruction: str, content: str, tokens: int) -> str:
        async with aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=20),
            headers={"Authorization": f"Bearer {self.api_key}"},
        ) as client:
            async with client.post(
                f"{self.base_url}/chat/completions",
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": instruction},
                        {"role": "user", "content": content},
                    ],
                    "max_tokens": tokens,
                },
                allow_redirects=False,
            ) as response:
                response.raise_for_status()
                result = await response.json()
        answer = result["choices"][0]["message"]["content"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Пустой ответ провайдера")
        return answer.strip()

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
        if answer.startswith("```"):
            answer = answer.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        return answer
