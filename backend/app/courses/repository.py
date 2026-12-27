from metaorm import BaseRepository

from backend.app.core.persistence import IdFilter
from backend.app.courses.models import Course, CourseTable


class CourseRepository(BaseRepository[Course], table=CourseTable, filter_=IdFilter, dto=Course):
    pass
