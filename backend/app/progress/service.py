from backend.app.exercises.repository import AttemptFilter
from backend.app.progress.schemas import LessonProgress, Progress


class ProgressService:
    def __init__(self, lessons, exercises, attempts, vocabulary, training):
        self.lessons = lessons
        self.exercises = exercises
        self.attempts = attempts
        self.vocabulary = vocabulary
        self.training = training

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
                    percentage=round(solved / len(ids) * 100, 1) if ids else 0,
                    completed=lesson.published and bool(ids) and solved == len(ids),
                )
            )
        checked = [a for a in attempts if a.status != "timeout"]
        correct = sum(a.correct for a in checked)
        return Progress(
            attempts=len(attempts),
            correct_attempts=correct,
            incorrect_attempts=len(checked) - correct,
            timeout_attempts=len(attempts) - len(checked),
            accuracy=round(correct / len(checked) * 100, 1) if checked else 0,
            personal_words=await self.vocabulary.count_personal(user_id),
            audio_listens=await self.training.count_listens(user_id),
            completed_lessons=sum(row.completed for row in rows),
            lessons=rows,
        )
