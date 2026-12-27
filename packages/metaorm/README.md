# MetaORM

Standalone extraction of the extended internal ABIE MetaORM, revision
`a8ae944461f8615231298dcbb6597f06ae854bf2`, path `src/libs/metaorm`.
Authorized by repository owner; this is **not** the PyPI namesake.

Import `metaorm`: BaseTable, BaseRepository, BaseFilter, RepositorySettings,
RepositoriesContainer. CRUD, DTO mapping, filters, transaction context,
nested transactions, bounded local admission, connection retry and PostgreSQL
pooling are retained. The Redis client and NATS distributed maintenance/
telemetry control plane are ABIE-specific and intentionally excluded from
this standalone package; local pause/resume is available on the gate.
No application secrets/config are included.

Install/test via `uv sync && uv run pytest`. Package name `eng-metaorm`
avoids collision; import name is `metaorm`.
