from uuid import UUID

from metaorm import BaseRepository

from backend.app.core.persistence import IdFilter
from backend.app.training.models import TrainingSession, TrainingSessionTable


class TrainingSessionFilter(IdFilter):
    user_id: UUID | None = None


class TrainingSessionRepository(
    BaseRepository[TrainingSession],
    table=TrainingSessionTable,
    filter_=TrainingSessionFilter,
    dto=TrainingSession,
):
    pass
