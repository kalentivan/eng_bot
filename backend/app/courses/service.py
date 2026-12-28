from backend.app.courses.repository import CourseRepository


class CourseService:
    def __init__(self, repo: CourseRepository):
        self.repo = repo

    async def list(self):
        return [item async for item in self.repo.get_items()]
