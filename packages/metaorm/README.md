# MetaORM

Самостоятельное выделение расширенной внутренней MetaORM из ABIE:
ревизия `a8ae944461f8615231298dcbb6597f06ae854bf2`, каталог `src/libs/metaorm`.
Перенос разрешён владельцем репозитория. Это **не** одноимённый пакет PyPI.

Импорт `metaorm`: BaseTable, BaseRepository, BaseFilter, RepositorySettings,
RepositoriesContainer. Сохранены CRUD, DTO, фильтры, контекст транзакций,
вложенные транзакции, ограниченная локальная очередь допуска, повтор
подключения и настройки пула PostgreSQL/PgBouncer. Redis и NATS-события
управления инфраструктурой ABIE исключены из автономного пакета; шлюз
допуска поддерживает локальные pause/resume.

Установка и тестирование: `uv sync --locked && uv run pytest`.
Имя дистрибутива `eng-metaorm` исключает конфликт с PyPI; импорт `metaorm`.
