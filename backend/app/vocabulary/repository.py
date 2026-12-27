from metaorm import BaseRepository

from app.core.persistence import IdFilter
from app.vocabulary.models import Word, WordTable


class WordRepository(BaseRepository[Word], table=WordTable, filter_=IdFilter, dto=Word):
    pass
