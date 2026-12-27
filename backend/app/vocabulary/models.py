from typing import ClassVar

from metaorm import Field

from backend.app.core.persistence import DTO, EntityTable


class Word(DTO):
    english: str
    russian: str
    example: str = ""


class WordTable(EntityTable[Word], table=True):
    __tablename__ = "words"
    dto_type: ClassVar = Word
    english: str = Field(unique=True, max_length=120, index=True)
    russian: str = Field(max_length=200)
    example: str = ""
