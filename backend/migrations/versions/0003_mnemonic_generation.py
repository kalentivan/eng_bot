"""mnemonic_generation

Revision ID: 0003
Revises: 0002
"""

from alembic import op
import sqlalchemy as sa
import sqlmodel


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    # Изменение схемы генераций и связей с личными ассоциациями.
    op.create_table(
        "mnemonic_generations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("word_id", sa.Uuid(), nullable=True),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.Column("input_hash", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
        sa.Column("cache_key", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("text", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("svg", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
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
        sa.UniqueConstraint("user_id", "request_id"),
    )
    with op.batch_alter_table("mnemonic_generations", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_mnemonic_generations_cache_key"), ["cache_key"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_mnemonic_generations_created_at"), ["created_at"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_mnemonic_generations_user_id"), ["user_id"], unique=False
        )

    with op.batch_alter_table("associations", schema=None) as batch_op:
        batch_op.add_column(sa.Column("image_id", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "image_description", sqlmodel.sql.sqltypes.AutoString(length=2000), nullable=True
            )
        )
        batch_op.create_foreign_key(
            "fk_associations_image", "mnemonic_generations", ["image_id"], ["id"]
        )


def downgrade():
    # Изменение схемы генераций и связей с личными ассоциациями.
    with op.batch_alter_table("associations", schema=None) as batch_op:
        batch_op.drop_constraint("fk_associations_image", type_="foreignkey")
        batch_op.drop_column("image_description")
        batch_op.drop_column("image_id")

    with op.batch_alter_table("mnemonic_generations", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_mnemonic_generations_user_id"))
        batch_op.drop_index(batch_op.f("ix_mnemonic_generations_created_at"))
        batch_op.drop_index(batch_op.f("ix_mnemonic_generations_cache_key"))

    op.drop_table("mnemonic_generations")
