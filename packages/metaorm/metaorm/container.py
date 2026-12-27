import contextvars
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import TypeVar
from uuid6 import uuid7

from sqlalchemy import event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.pool import NullPool
from sqlmodel.ext.asyncio.session import AsyncSession

from .admission import GuardedEngine
from .settings import RepositorySettings


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(_type, _compiler, **_kw):
    return "JSON"


RepositoryType = TypeVar("RepositoryType", bound="BaseRepository")  # noqa: F821


class RepositoriesContainer:

    def __init__(self, settings: RepositorySettings):
        engine_parameters = {"url": settings.dsn, "pool_recycle": settings.pool_recycle}
        if not settings.dsn.startswith("sqlite"):
            if settings.external_pooler:
                engine_parameters["poolclass"] = NullPool
                # PgBouncer transaction pooling rejects arbitrary startup
                # parameters such as search_path. PostgreSQL owns the schema
                # default for pooled connections; see DB bootstrap.
                engine_parameters["connect_args"] = {
                    "prepared_statement_cache_size": 0,
                    "statement_cache_size": 0,
                    "prepared_statement_name_func": lambda: f"__asyncpg_{uuid7()}__",
                }
            else:
                engine_parameters["connect_args"] = {
                    "server_settings": {"search_path": settings.database_schema},
                }
                engine_parameters["pool_timeout"] = settings.pool_timeout
                engine_parameters["pool_size"] = settings.pool_size
                engine_parameters["max_overflow"] = settings.max_overflow
                engine_parameters["pool_pre_ping"] = True

        self._engine = create_async_engine(**engine_parameters)
        self._guarded_engine = GuardedEngine(self._engine)
        if not settings.dsn.startswith("sqlite"):
            # PgBouncer uses transaction pooling, so a session-level search_path
            # is not a safe client-side invariant. Pin the configured schema for every
            # SQLAlchemy transaction, for both pooled and direct connections.
            schema = self._engine.sync_engine.dialect.identifier_preparer.quote(
                settings.database_schema
            )

            @event.listens_for(self._engine.sync_engine, "begin")
            def _set_transaction_search_path(connection) -> None:
                # Application timestamps are naive UTC. SQL defaults and
                # recovery predicates must use the same clock convention.
                connection.exec_driver_sql("SET LOCAL TIME ZONE 'UTC'")
                connection.exec_driver_sql(
                    f"SET LOCAL search_path TO {schema}, public"
                )

            @event.listens_for(self._engine.sync_engine, "before_cursor_execute")
            def _db_query_started(connection, _cursor, _statement, _parameters, _context, _executemany) -> None:
                connection.info["_abie_query_started"] = self._db_gate.query_started()

            @event.listens_for(self._engine.sync_engine, "after_cursor_execute")
            def _db_query_finished(connection, _cursor, _statement, _parameters, _context, _executemany) -> None:
                started = connection.info.pop("_abie_query_started", None)
                if started is not None:
                    self._db_gate.query_finished(started)

            @event.listens_for(self._engine.sync_engine, "handle_error")
            def _db_query_failed(exception_context) -> None:
                connection = exception_context.connection
                if connection is None:
                    return
                started = connection.info.pop("_abie_query_started", None)
                if started is not None:
                    self._db_gate.query_finished(started)

        self._session_context = contextvars.ContextVar("session_context", default=None)
        self._db_gate = self._guarded_engine.gate

    @property
    def engine(self) -> AsyncEngine:
        return self._engine

    @property
    def session(self) -> AsyncSession | None:
        return self._session_context.get(None)

    async def create_tables(self, *repository_classes: type[RepositoryType]) -> None:
        repositories = [self.get_repository(repository_class=c) for c in repository_classes]
        for repository in repositories:
            await repository.create_tables()

    @asynccontextmanager
    async def transaction(self) -> AsyncGenerator[AsyncSession]:
        existing_session = self._session_context.get(None)
        if existing_session is not None:
            yield existing_session
            return
        # from src.core.db.locks import checkpoint_locks
        # await checkpoint_locks()
        async with self._guarded_engine.connect() as connection:
            async with AsyncSession(bind=connection, expire_on_commit=False) as session:
                token = self._session_context.set(session)
                try:
                    async with session.begin():
                        yield session
                finally:
                    self._session_context.reset(token)

    @asynccontextmanager
    async def nested_transaction(self) -> AsyncGenerator[AsyncSession]:
        existing_session = self._session_context.get(None)
        if existing_session is not None:
            async with existing_session.begin_nested():
                yield existing_session
            return
        # from src.core.db.locks import checkpoint_locks
        # await checkpoint_locks()
        async with self._guarded_engine.connect() as connection:
            async with AsyncSession(bind=connection, expire_on_commit=False) as session:
                token = self._session_context.set(session)
                try:
                    async with session.begin_nested():
                        yield session
                finally:
                    self._session_context.reset(token)

    @asynccontextmanager
    async def database_operation(self):
        """Register a direct engine operation in the maintenance drain."""
        async with self._db_gate.operation():
            yield

    def get_repository(self, repository_class: type[RepositoryType]) -> RepositoryType:
        return repository_class(container=self)

    async def close(self) -> None:
        await self._engine.dispose()
