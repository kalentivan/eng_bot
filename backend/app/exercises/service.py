import unicodedata
from datetime import UTC, datetime
from uuid import uuid4

from backend.app.core.errors import Conflict, NotFound
from backend.app.core.logging import logged_operation, logger
from backend.app.core.persistence import IdFilter
from backend.app.exercises.models import Attempt
from backend.app.exercises.repository import ExerciseFilter


def normalize(value: str) -> str:
    return (
        " ".join(unicodedata.normalize("NFKC", value).casefold().replace("’", "'").split())
        .rstrip(".!?")
        .strip()
    )


class ExerciseService:
    def __init__(self, exercises, attempts, lessons, training):
        self.exercises = exercises
        self.attempts = attempts
        self.lessons = lessons
        self.training = training

    async def list(self, lesson_id=None, kind=None):
        if lesson_id is not None:
            await self.lessons.get(lesson_id)
        items = [
            i
            async for i in self.exercises.get_items(
                ExerciseFilter(
                    **{
                        k: v
                        for k, v in {"lesson_id": lesson_id, "kind": kind}.items()
                        if v is not None
                    }
                )
            )
        ]
        return sorted(items, key=lambda i: (i.lesson_id, i.position))

    @logged_operation()
    async def answer(self, user_id, exercise_id, request):
        exercise = await self.exercises.get_item(IdFilter(id=exercise_id))
        if exercise is None or not (await self.lessons.get(exercise.lesson_id)).published:
            raise NotFound("Упражнение не найдено")
        if request.session_id is not None:
            await self.training.get(user_id, request.session_id)
        correct = normalize(request.answer) in {normalize(a) for a in exercise.accepted_answers}
        result = await self.attempts.record(
            Attempt(
                id=uuid4(),
                user_id=user_id,
                exercise_id=exercise_id,
                request_id=request.request_id,
                answer=request.answer,
                correct=correct,
                explanation=exercise.explanation,
                session_id=request.session_id,
                created_at=datetime.now(UTC),
            )
        )
        if (result.exercise_id, result.answer, result.session_id) != (
            exercise_id,
            request.answer,
            request.session_id,
        ):
            raise Conflict("Этот идентификатор запроса уже использован для другого ответа")
        logger.bind(
            user_id=user_id,
            exercise_id=exercise_id,
            request_id=request.request_id,
            correct=result.correct,
            attempt_id=result.id,
        ).info("Ответ обработан")
        return result
