"""Проверка формата начального учебного контента без подключения к БД."""

from typing import Annotated, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TextBlock(StrictModel):
    type: Literal["theory", "example", "diagram"]
    title: str
    text: str


class TableBlock(StrictModel):
    type: Literal["table"]
    title: str
    columns: list[str] = Field(min_length=1)
    rows: list[list[str]]

    @model_validator(mode="after")
    def check_rows(self):
        if any(len(row) != len(self.columns) for row in self.rows):
            raise ValueError("Ширина строк должна совпадать с количеством столбцов")
        return self


class ReferenceBlock(StrictModel):
    type: Literal["quiz", "vocabulary", "voice-training"]
    title: str
    text: str


Block = Annotated[TextBlock | TableBlock | ReferenceBlock, Field(discriminator="type")]


class ExerciseSeed(StrictModel):
    key: str = Field(pattern=r"^[a-z0-9-]+$")
    kind: Literal["choice", "text", "phrase"]
    prompt: str
    options: list[str] = []
    accepted_answers: list[str] = Field(min_length=1)
    explanation: str

    @model_validator(mode="after")
    def valid_answers(self):
        if not all(a.strip() for a in self.accepted_answers):
            raise ValueError("Пустой допустимый ответ")
        if self.kind == "choice" and (
            len(self.options) < 2 or not set(self.accepted_answers) <= set(self.options)
        ):
            raise ValueError("Варианты ответа должны содержать допустимый ответ")
        return self


class LessonSeed(StrictModel):
    key: str = Field(pattern=r"^[a-z0-9-]+$")
    position: int = Field(ge=1, le=16)
    title: str
    summary: str
    published: bool
    video_url: str | None = Field(default=None, max_length=2048)
    words: list[str] = []
    blocks: list[Block] = []
    exercises: list[ExerciseSeed] = []

    @model_validator(mode="after")
    def valid_lesson(self):
        if self.video_url:
            url = urlparse(self.video_url)
            if url.scheme != "https" or not url.hostname or url.username or url.password:
                raise ValueError("Видео должно быть разрешённой HTTPS-ссылкой")
        if len(set(w.casefold() for w in self.words)) != len(self.words):
            raise ValueError("Слова урока повторяются")
        if self.published and (not self.blocks or not self.exercises):
            raise ValueError("Опубликованный урок должен иметь блоки и упражнения")
        if not self.published and self.exercises:
            raise ValueError("Черновик не должен содержать доступных упражнений")
        if len({e.key for e in self.exercises}) != len(self.exercises):
            raise ValueError("Ключи упражнений повторяются")
        return self


class CourseSeed(StrictModel):
    slug: str = Field(pattern=r"^[a-z0-9-]+$")
    title: str
    lessons: list[LessonSeed]

    @model_validator(mode="after")
    def valid_course(self):
        if sorted(lesson.position for lesson in self.lessons) != list(range(1, 17)):
            raise ValueError("Ожидаются 16 уникальных позиций")
        if len({lesson.key for lesson in self.lessons}) != len(self.lessons):
            raise ValueError("Ключи уроков повторяются")
        return self


class WordSeed(StrictModel):
    english: str = Field(min_length=1, max_length=120)
    russian: str = Field(min_length=1, max_length=200)
    transcription: str | None = Field(default=None, max_length=120)
    example: str = ""
