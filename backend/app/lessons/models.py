from typing import ClassVar
from uuid import UUID

from metaorm import Field
from sqlalchemy import JSON, UniqueConstraint

from backend.app.core.content_schema import Block
from backend.app.core.persistence import DTO, EntityTable


class Lesson(DTO):
    course_id: UUID
    position: int
    title: str
    summary: str
    video_url: str | None = None
    published: bool = False
    blocks: list[Block] = []


class LessonTable(EntityTable[Lesson], table=True):
    __tablename__ = "lessons"
    __table_args__ = (UniqueConstraint("course_id", "position"),)
    dto_type: ClassVar = Lesson
    course_id: UUID = Field(foreign_key="courses.id", index=True)
    position: int
    title: str = Field(max_length=200)
    summary: str
    video_url: str | None = Field(default=None, max_length=2048)
    published: bool = False
    blocks: list[dict] = Field(default_factory=list, sa_type=JSON)
