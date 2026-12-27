import unicodedata
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from backend.app.core.errors import Conflict, NotFound
from backend.app.core.logging import logged_operation, logger
from backend.app.core.persistence import IdFilter
from backend.app.exercises.models import Attempt, AttemptTicket
from backend.app.exercises.repository import AttemptFilter, AttemptTicketFilter, ExerciseFilter
from backend.app.exercises.schemas import TicketView


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def normalize(value: str) -> str:
    return (
        " ".join(unicodedata.normalize("NFKC", value).casefold().replace("’", "'").split())
        .strip(" .!?,;:¿¡")
        .strip()
    )


class ExerciseService:
    def __init__(self, exercises, attempts, tickets, lessons, training, limit_seconds=5):
        self.exercises = exercises
        self.attempts = attempts
        self.tickets = tickets
        self.limit_seconds = limit_seconds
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

    async def get(self, exercise_id):
        exercise = await self.exercises.get_item(IdFilter(id=exercise_id))
        if exercise is None or not (await self.lessons.get(exercise.lesson_id)).published:
            raise NotFound("Упражнение не найдено")
        return exercise

    async def issue(self, user_id, exercise_id, request):
        exercise = await self.get(exercise_id)
        if request.session_id is not None:
            session = await self.training.get(user_id, request.session_id)
            if session.mode != "written":
                raise Conflict("Эта сессия предназначена для аудио")
        direction = request.direction if exercise.kind == "phrase" else "completion"
        now = datetime.now(UTC)
        ticket = await self.tickets.issue(
            AttemptTicket(
                id=uuid4(),
                user_id=user_id,
                exercise_id=exercise_id,
                client_request_id=request.request_id,
                issued_at=now,
                deadline=now + timedelta(seconds=self.limit_seconds),
                direction=direction,
                session_id=request.session_id,
            )
        )
        if (ticket.exercise_id, ticket.direction, ticket.session_id) != (
            exercise_id,
            direction,
            request.session_id,
        ):
            raise Conflict("Этот идентификатор уже использован для другого задания")
        prompt = exercise.accepted_answers[0] if direction == "en_ru" else exercise.prompt
        return TicketView(
            id=ticket.id,
            exercise_id=exercise_id,
            prompt=prompt,
            options=exercise.options if direction == "completion" else [],
            direction=direction,
            deadline=utc(ticket.deadline),
            remaining_ms=max(
                0, int((utc(ticket.deadline) - datetime.now(UTC)).total_seconds() * 1000)
            ),
        )

    @logged_operation()
    async def answer(self, user_id, exercise_id, request):
        ticket = await self.tickets.get_item(
            AttemptTicketFilter(id=request.request_id, user_id=user_id)
        )
        if ticket is None or ticket.exercise_id != exercise_id:
            raise NotFound("Задание не выдано или недоступно")
        if request.session_id is not None and request.session_id != ticket.session_id:
            raise Conflict("Сессия задания не совпадает")
        previous = await self.attempts.get_item(
            AttemptFilter(user_id=user_id, request_id=ticket.id)
        )
        if previous is not None:
            if previous.answer != request.answer:
                raise Conflict("Этот идентификатор уже использован для другого ответа")
            return previous
        exercise = await self.get(exercise_id)
        now = datetime.now(UTC)
        accepted = [exercise.prompt] if ticket.direction == "en_ru" else exercise.accepted_answers
        timed_out = now >= utc(ticket.deadline)
        if not timed_out and not request.answer.strip():
            raise Conflict("Ответ пуст, время ещё есть")
        correct = not timed_out and normalize(request.answer) in {normalize(a) for a in accepted}
        status = "timeout" if timed_out else "correct" if correct else "incorrect"
        result = await self.attempts.record(
            Attempt(
                id=ticket.id,
                user_id=user_id,
                exercise_id=exercise_id,
                request_id=ticket.id,
                answer=request.answer,
                correct=correct,
                status=status,
                duration_ms=max(0, int((now - utc(ticket.issued_at)).total_seconds() * 1000)),
                direction=ticket.direction,
                correct_answer=accepted[0],
                explanation=exercise.explanation,
                session_id=ticket.session_id,
                created_at=now,
            )
        )
        if result.answer != request.answer:
            raise Conflict("Этот идентификатор уже использован для другого ответа")
        logger.bind(
            user_id=user_id, exercise_id=exercise_id, attempt_id=result.id, status=result.status
        ).info("Ответ обработан")
        return result
