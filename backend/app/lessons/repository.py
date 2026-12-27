from uuid import UUID

from metaorm import BaseRepository

from app.core.persistence import IdFilter
from app.lessons.models import Lesson, LessonTable


class LessonFilter(IdFilter):
    course_id: UUID | None = None


class LessonRepository(BaseRepository[Lesson], table=LessonTable, filter_=LessonFilter, dto=Lesson):
    pass
