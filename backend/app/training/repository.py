from metaorm import BaseRepository
from app.core.persistence import IdFilter
from app.training.models import TrainingSession, TrainingSessionTable
from uuid import UUID

class TrainingSessionFilter(IdFilter):
    user_id: UUID | None = None


class TrainingSessionRepository(BaseRepository[TrainingSession], table=TrainingSessionTable, filter_=TrainingSessionFilter, dto=TrainingSession):
    pass
