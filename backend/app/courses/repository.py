from metaorm import BaseRepository

from app.core.persistence import IdFilter
from app.courses.models import Course, CourseTable


class CourseRepository(BaseRepository[Course], table=CourseTable, filter_=IdFilter, dto=Course):
    pass
