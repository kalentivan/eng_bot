from pydantic import BaseModel, Field


class RepositorySettings(BaseModel):
    dsn: str = Field(
        default="sqlite+aiosqlite:///db.sqlite3", pattern=r"^.+://"
    )
    pool_size: int = Field(default=5, ge=1)
    max_overflow: int = Field(default=1, ge=0)
    pool_recycle: int = Field(default=600, ge=1)
    pool_timeout: int = Field(default=15, ge=1)
    external_pooler: bool = Field(default=False)
    database_schema: str = Field(default="public", min_length=1)
