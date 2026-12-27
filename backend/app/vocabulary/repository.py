from metaorm import BaseRepository

from backend.app.core.persistence import IdFilter
from backend.app.vocabulary.models import Word, WordTable


class WordRepository(BaseRepository[Word], table=WordTable, filter_=IdFilter, dto=Word):
    pass
