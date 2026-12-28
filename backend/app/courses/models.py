from typing import ClassVar

from metaorm import Field

from backend.app.core.persistence import DTO, EntityTable


class Course(DTO):
    slug: str
    title: str


class CourseTable(EntityTable[Course], table=True):
    __tablename__ = "courses"
    dto_type: ClassVar = Course
    slug: str = Field(unique=True, max_length=80)
    title: str = Field(max_length=200)
