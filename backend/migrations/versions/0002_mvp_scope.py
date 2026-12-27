"""Расширение контракта MVP

Revision ID: 0002
Revises: 0001
"""

from alembic import op
import sqlalchemy as sa
import sqlmodel


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    # Создание связей и полей обновлённого MVP.
    op.create_table(
        "personal_words",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("word_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["word_id"],
            ["words.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "word_id"),
    )
    with op.batch_alter_table("personal_words", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_personal_words_user_id"), ["user_id"], unique=False)

    op.create_table(
        "lesson_words",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lesson_id", sa.Uuid(), nullable=False),
        sa.Column("word_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["lesson_id"],
            ["lessons.id"],
        ),
        sa.ForeignKeyConstraint(
            ["word_id"],
            ["words.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lesson_id", "word_id"),
    )
    with op.batch_alter_table("lesson_words", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_lesson_words_lesson_id"), ["lesson_id"], unique=False)

    op.create_table(
        "attempt_tickets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("exercise_id", sa.Uuid(), nullable=False),
        sa.Column("client_request_id", sa.Uuid(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deadline", sa.DateTime(timezone=True), nullable=False),
        sa.Column("direction", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(
            ["exercise_id"],
            ["exercises.id"],
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["training_sessions.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "client_request_id"),
    )
    with op.batch_alter_table("attempt_tickets", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_attempt_tickets_exercise_id"), ["exercise_id"], unique=False
        )
        batch_op.create_index(batch_op.f("ix_attempt_tickets_user_id"), ["user_id"], unique=False)

    op.create_table(
        "audio_listens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("exercise_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("direction", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["exercise_id"],
            ["exercises.id"],
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["training_sessions.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "request_id"),
    )
    with op.batch_alter_table("audio_listens", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_audio_listens_user_id"), ["user_id"], unique=False)

    with op.batch_alter_table("attempts", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "status",
                sqlmodel.sql.sqltypes.AutoString(length=16),
                nullable=False,
                server_default="incorrect",
            )
        )
        batch_op.add_column(
            sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0")
        )
        batch_op.add_column(
            sa.Column(
                "direction",
                sqlmodel.sql.sqltypes.AutoString(length=16),
                nullable=False,
                server_default="ru_en",
            )
        )
        batch_op.add_column(
            sa.Column(
                "correct_answer",
                sqlmodel.sql.sqltypes.AutoString(),
                nullable=False,
                server_default="",
            )
        )

    with op.batch_alter_table("lessons", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("video_url", sqlmodel.sql.sqltypes.AutoString(length=2048), nullable=True)
        )

    with op.batch_alter_table("training_sessions", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "mode",
                sqlmodel.sql.sqltypes.AutoString(length=16),
                nullable=False,
                server_default="written",
            )
        )

    with op.batch_alter_table("words", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("transcription", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True)
        )

    # Сохраняем существующие ассоциации и результаты при обновлении БД.
    op.execute(
        "INSERT INTO personal_words (id, user_id, word_id, created_at) SELECT id, user_id, word_id, updated_at FROM associations"
    )
    op.execute("UPDATE attempts SET status = CASE WHEN correct THEN 'correct' ELSE 'incorrect' END")
    op.execute(
        "UPDATE attempts SET direction = 'completion' WHERE exercise_id IN (SELECT id FROM exercises WHERE kind <> 'phrase')"
    )


def downgrade():
    # Создание связей и полей обновлённого MVP.
    with op.batch_alter_table("words", schema=None) as batch_op:
        batch_op.drop_column("transcription")

    with op.batch_alter_table("training_sessions", schema=None) as batch_op:
        batch_op.drop_column("mode")

    with op.batch_alter_table("lessons", schema=None) as batch_op:
        batch_op.drop_column("video_url")

    with op.batch_alter_table("attempts", schema=None) as batch_op:
        batch_op.drop_column("correct_answer")
        batch_op.drop_column("direction")
        batch_op.drop_column("duration_ms")
        batch_op.drop_column("status")

    with op.batch_alter_table("audio_listens", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_audio_listens_user_id"))

    op.drop_table("audio_listens")
    with op.batch_alter_table("attempt_tickets", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_attempt_tickets_user_id"))
        batch_op.drop_index(batch_op.f("ix_attempt_tickets_exercise_id"))

    op.drop_table("attempt_tickets")
    with op.batch_alter_table("lesson_words", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_lesson_words_lesson_id"))

    op.drop_table("lesson_words")
    with op.batch_alter_table("personal_words", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_personal_words_user_id"))

    op.drop_table("personal_words")
