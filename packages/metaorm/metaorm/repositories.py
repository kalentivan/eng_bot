from collections.abc import AsyncGenerator, Sequence
from typing import Any, TypeVar

from pydantic import BaseModel
from pydantic_filters import BaseFilter, BasePagination, BaseSort
from pydantic_filters.drivers.sqlalchemy import append_to_statement
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import delete, insert, select, update
from sqlmodel.ext.asyncio.session import AsyncSession

from .container import RepositoriesContainer
from .exceptions import AlreadyExistsError, DatabaseException
from .settings import RepositorySettings
from .tables import BaseTable

TDTO = TypeVar(
    "TDTO",
    bound=BaseModel,
)


class BaseRepository[TDTO]:
    """Базовый репозиторий CRUD-операций MetaORM."""

    def __init_subclass__(
            cls,
            table: type[BaseTable] | None = None,
            filter_: type[BaseFilter] | None = None,
            dto: type[BaseModel] | None = None,
            **kwargs,
    ) -> None:
        """Регистрирует таблицу, фильтр и DTO репозитория."""
        super().__init_subclass__(**kwargs)

        if (table := table or getattr(cls, "_table_type", None)) is None:
            raise TypeError(
                f"{cls.__name__} must specify 'table' keyword argument"
            )

        if (filter_ := filter_ or getattr(cls, "_filter_type", None)) is None:
            raise TypeError(
                f"{cls.__name__} must specify 'filter_' keyword argument"
            )

        cls._table_type = table
        cls._filter_type = filter_
        cls._dto_type = dto or getattr(cls, "_dto_type", None)

    def __init__(
            self,
            settings: RepositorySettings | None = None,
            container: RepositoriesContainer | None = None,
    ) -> None:
        """Создаёт репозиторий на существующем или новом контейнере."""
        if container is not None:
            self._container = container
        elif settings is not None:
            self._container = RepositoriesContainer(settings=settings)
        else:
            raise TypeError("Either 'container' or 'settings' must be provided")

    async def get_items_count(
            self,
            filter_: BaseFilter | None = None,
    ) -> int:
        """Возвращает количество записей по фильтру."""
        table = self.get_table_type()
        statement = select(func.count()).select_from(table)
        statement = append_to_statement(
            statement=statement,
            model=table,
            filter_=filter_,
        )

        async with self.transaction():
            result = await self.session.exec(statement)
            count = result.one()

        return int(count)

    async def get_item(
            self,
            filter_: BaseFilter | None = None,
            sort: BaseSort | None = None,
            options: Sequence[Any] | None = None,
    ) -> TDTO | None:
        """Возвращает первую найденную запись или None."""
        table = self.get_table_type()

        statement = select(table)
        statement = append_to_statement(
            statement=statement,
            model=table,
            filter_=filter_,
            sort=sort,
        ).limit(1)

        if options:
            statement = statement.options(*options)

        async with self.transaction():
            result = await self.session.exec(statement)
            db_item = result.first()

        return (
            self._convert_from_table(db_item) if db_item is not None else None
        )

    async def get_items(
            self,
            filter_: BaseFilter | None = None,
            pagination: BasePagination | None = None,
            sort: BaseSort | None = None,
            options: Sequence[Any] | None = None,
    ) -> AsyncGenerator[TDTO]:
        """Возвращает записи по фильтру без удержания транзакции при yield."""
        table = self.get_table_type()
        statement = select(table)
        statement = append_to_statement(
            statement=statement,
            model=table,
            filter_=filter_,
            pagination=pagination,
            sort=sort,
        )
        if options:
            statement = statement.options(*options)

        async with self.transaction():
            result = await self.session.exec(statement)
            db_items = result.all()

        for db_item in db_items:
            yield self._convert_from_table(db_item)

    async def create_item(
            self,
            item: BaseModel,
    ) -> TDTO:
        """Создаёт запись и возвращает сохранённый DTO."""
        table = self.get_table_type()
        values = self._convert_to_table(item).to_values()

        statement = insert(table).values(values).returning(table)

        async with self.transaction():
            try:
                result = await self.session.exec(statement)

            except IntegrityError as error:
                self._raise_integrity_error(
                    error=error,
                    table=table,
                )

            db_item = result.scalar_one()

        return self._convert_from_table(db_item)

    async def update_item(
            self,
            filter_: BaseFilter | None = None,
            options: Sequence[Any] | None = None,
            **values,
    ) -> TDTO | None:
        """Обновляет первую найденную запись и возвращает её."""
        table = self.get_table_type()

        statement = update(table)
        statement = append_to_statement(
            statement=statement,
            model=table,
            filter_=filter_,
        )
        statement = statement.values(**values).returning(table)

        if options:
            statement = statement.options(*options)

        async with self.transaction():
            result = await self.session.exec(statement)
            db_item = result.scalars().first()

        return (
            self._convert_from_table(db_item) if db_item is not None else None
        )

    async def update_items(
            self,
            filter_: BaseFilter | None = None,
            options: Sequence[Any] | None = None,
            **values,
    ) -> AsyncGenerator[TDTO]:
        """Обновляет записи и возвращает их после закрытия транзакции."""
        table = self.get_table_type()

        statement = update(table)
        statement = append_to_statement(
            statement=statement,
            model=table,
            filter_=filter_,
        )
        statement = statement.values(**values).returning(table)
        if options:
            statement = statement.options(*options)

        async with self.transaction():
            result = await self.session.exec(statement)
            db_items = result.scalars().all()

        for db_item in db_items:
            yield self._convert_from_table(db_item)

    async def delete_items(
            self,
            filter_: BaseFilter | None = None,
    ) -> None:
        """Удаляет все записи, соответствующие фильтру."""
        table = self.get_table_type()
        statement = delete(table)
        statement = append_to_statement(
            statement=statement,
            model=table,
            filter_=filter_,
        )

        async with self.transaction():
            await self.session.exec(statement)

    @property
    def session(self) -> AsyncSession | None:
        """Возвращает текущую session контейнера."""
        return self._container.session

    @property
    def transaction(self):
        """Возвращает transaction context manager контейнера."""
        return self._container.transaction

    @property
    def nested_transaction(self):
        """Возвращает nested transaction context manager контейнера."""
        return self._container.nested_transaction

    async def create_tables(self) -> None:
        """Создаёт таблицу репозитория."""
        table = self.get_table_type()

        async with self._container.database_operation():
            async with self._container.engine.begin() as connection:
                await connection.run_sync(
                    table.metadata.create_all,
                    tables=[table.__table__],
                )

    def _convert_to_table(self, item: BaseModel) -> BaseModel:
        table = self.get_table_type()
        if isinstance(item, table):
            return item
        return table.from_item(item=item)

    def _convert_from_table(self, table: BaseTable) -> BaseModel:
        if self.get_dto_type() is None:
            return table
        return table.to_item()

    @staticmethod
    def _raise_integrity_error(
            error: IntegrityError,
            table: type[BaseTable],
    ) -> None:
        """Преобразует SQLAlchemy IntegrityError в ошибки MetaORM."""
        error_message = str(error.orig).lower()

        if "unique" in error_message or "duplicate" in error_message:
            raise AlreadyExistsError(
                f"Record for model '{table.__name__}' already exists"
            ) from error

        raise DatabaseException(
            f"Integrity error for model '{table.__name__}'"
        ) from error

    @classmethod
    def get_table_type(cls) -> type[BaseTable]:
        """Возвращает ORM-модель репозитория."""
        return cls._table_type

    @classmethod
    def get_filter_type(cls) -> type[BaseFilter]:
        """Возвращает тип фильтра репозитория."""
        return cls._filter_type

    @classmethod
    def get_dto_type(cls) -> type[BaseModel] | None:
        """Возвращает DTO репозитория."""
        return cls._dto_type
