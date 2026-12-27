from backend.app.exercises.repository import AttemptFilter
from backend.app.progress.schemas import LessonProgress, Progress


class ProgressService:
    def __init__(self, lessons, exercises, attempts):
        self.lessons = lessons
        self.exercises = exercises
        self.attempts = attempts

    async def get(self, user_id):
        attempts = [a async for a in self.attempts.get_items(AttemptFilter(user_id=user_id))]
        correct_ids = {a.exercise_id for a in attempts if a.correct}
        exercises = await self.exercises.list()
        rows = []
        for lesson in await self.lessons.list():
            ids = {e.id for e in exercises if e.lesson_id == lesson.id}
            solved = len(ids & correct_ids)
            rows.append(
                LessonProgress(
                    lesson_id=lesson.id,
                    total=len(ids),
                    correct=solved,
                    completed=lesson.published and bool(ids) and solved == len(ids),
                )
            )
        return Progress(
            attempts=len(attempts),
            correct_attempts=sum(a.correct for a in attempts),
            completed_lessons=sum(row.completed for row in rows),
            lessons=rows,
        )
