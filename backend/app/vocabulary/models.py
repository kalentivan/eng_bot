from datetime import datetime
from typing import ClassVar
from uuid import UUID

from metaorm import Field
from sqlalchemy import DateTime, UniqueConstraint

from backend.app.core.persistence import DTO, EntityTable


class Word(DTO):
    english: str
    russian: str
    transcription: str | None = None
    example: str = ""


class PersonalWordView(Word):
    association_text: str | None = None
    image_id: UUID | None = None
    image_description: str | None = None


class WordTable(EntityTable[Word], table=True):
    __tablename__ = "words"
    dto_type: ClassVar = Word
    english: str = Field(unique=True, max_length=120, index=True)
    russian: str = Field(max_length=200)
    transcription: str | None = Field(default=None, max_length=120)
    example: str = ""


class LessonWord(DTO):
    lesson_id: UUID
    word_id: UUID


class LessonWordTable(EntityTable[LessonWord], table=True):
    __tablename__ = "lesson_words"
    __table_args__ = (UniqueConstraint("lesson_id", "word_id"),)
    dto_type: ClassVar = LessonWord
    lesson_id: UUID = Field(foreign_key="lessons.id", index=True)
    word_id: UUID = Field(foreign_key="words.id")


class PersonalWord(DTO):
    user_id: UUID
    word_id: UUID
    created_at: datetime


class PersonalWordTable(EntityTable[PersonalWord], table=True):
    __tablename__ = "personal_words"
    __table_args__ = (UniqueConstraint("user_id", "word_id"),)
    dto_type: ClassVar = PersonalWord
    user_id: UUID = Field(foreign_key="users.id", index=True)
    word_id: UUID = Field(foreign_key="words.id")
    created_at: datetime = Field(sa_type=DateTime(timezone=True))
