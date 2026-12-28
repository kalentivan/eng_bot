from backend.app.core.errors import NotFound
from backend.app.core.persistence import IdFilter
from backend.app.lessons.repository import LessonFilter, LessonRepository


class LessonService:
    def __init__(self, repo: LessonRepository):
        self.repo = repo

    async def list(self, course_id=None):
        items = [
            item
            async for item in self.repo.get_items(
                LessonFilter(**({"course_id": course_id} if course_id is not None else {}))
            )
        ]
        return sorted(items, key=lambda x: (x.course_id, x.position))

    async def get(self, lesson_id):
        lesson = await self.repo.get_item(IdFilter(id=lesson_id))
        if lesson is None:
            raise NotFound("Урок не найден")
        return lesson
