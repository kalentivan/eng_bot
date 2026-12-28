"""Идемпотентный импорт курса; не меняет попытки и личные данные."""

import asyncio
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from pydantic import TypeAdapter
from sqlalchemy import delete

from backend.app.core.config import Settings
from backend.app.core.content_schema import CourseSeed, WordSeed
from backend.app.core.logging import configure_logging, logger
from backend.app.core.model_registry import TABLES  # noqa: F401
from backend.app.core.persistence import create_container, insert_for
from backend.app.courses.models import CourseTable
from backend.app.exercises.models import ExerciseTable
from backend.app.integrations.s3 import S3
from backend.app.integrations.s3.curriculum import publish_curriculum
from backend.app.lessons.models import LessonTable
from backend.app.vocabulary.models import LessonWordTable, WordTable


def stable_id(key):
    return uuid5(NAMESPACE_URL, f"eng-trainer/v1/{key}")


def load_content(path: Path):
    course = CourseSeed.model_validate_json((path / "course.json").read_text(encoding="utf-8"))
    words = TypeAdapter(list[WordSeed]).validate_python(
        json.loads((path / "words.json").read_text(encoding="utf-8"))
    )
    if len({word.english.casefold() for word in words}) != len(words):
        raise ValueError("Слова должны быть уникальны")
    known = {word.english.casefold() for word in words}
    if any(w.casefold() not in known for lesson in course.lessons for w in lesson.words):
        raise ValueError("В уроке указано неизвестное слово")
    return course, words


async def upsert(session, table, values):
    stmt = insert_for(session, table).values(values)
    updates = {key: value for key, value in values.items() if key != "id"}
    await session.exec(stmt.on_conflict_do_update(index_elements=[table.id], set_=updates))


async def seed(container, path: Path):
    course, words = load_content(path)
    course_id = stable_id(course.slug)
    async with container.transaction() as session:
        await upsert(
            session, CourseTable, {"id": course_id, "slug": course.slug, "title": course.title}
        )
        for lesson in course.lessons:
            lesson_id = stable_id(f"{course.slug}/{lesson.key}")
            await upsert(
                session,
                LessonTable,
                {
                    "id": lesson_id,
                    "course_id": course_id,
                    "position": lesson.position,
                    "title": lesson.title,
                    "summary": lesson.summary,
                    "published": lesson.published,
                    "video_url": lesson.video_url,
                    "blocks": [b.model_dump() for b in lesson.blocks],
                },
            )
            for position, exercise in enumerate(lesson.exercises, 1):
                await upsert(
                    session,
                    ExerciseTable,
                    {
                        "id": stable_id(f"{course.slug}/{lesson.key}/{exercise.key}"),
                        "lesson_id": lesson_id,
                        "position": position,
                        **exercise.model_dump(exclude={"key"}),
                    },
                )
        for word in words:
            await upsert(
                session,
                WordTable,
                {"id": stable_id(f"word/{word.english.casefold()}"), **word.model_dump()},
            )
        for lesson in course.lessons:
            lesson_id = stable_id(f"{course.slug}/{lesson.key}")
            await session.exec(
                delete(LessonWordTable).where(LessonWordTable.lesson_id == lesson_id)
            )
            for word in lesson.words:
                word_id = stable_id(f"word/{word.casefold()}")
                await upsert(
                    session,
                    LessonWordTable,
                    {
                        "id": stable_id(f"{lesson_id}/{word_id}"),
                        "lesson_id": lesson_id,
                        "word_id": word_id,
                    },
                )
    return len(course.lessons), len(words)


async def main():
    settings = Settings()
    configure_logging(
        "migrate",
        level=settings.log_level,
        log_format=settings.log_format,
        health_log_mode=settings.health_log_mode,
    )
    container = create_container(settings.database_url)
    try:
        lessons, words = await seed(container, settings.content_dir)
        logger.bind(lesson_count=lessons, word_count=words).info("Импорт курса завершён")
        if settings.s3_enabled:
            async with S3(settings) as storage:
                await publish_curriculum(storage, settings.content_dir)
    finally:
        await container.close()


if __name__ == "__main__":
    asyncio.run(main())
