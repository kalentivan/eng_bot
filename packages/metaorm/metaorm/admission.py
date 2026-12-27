"""Bound connection acquisition without retrying SQL or external side effects."""

from __future__ import annotations

import asyncio
import os
import random
from contextlib import asynccontextmanager
from time import monotonic

from sqlalchemy import event

from .db_gate import get_database_gate


def transient_connect_error(error: BaseException) -> bool:
    """Classify driver/wrapper errors only at the connection acquisition boundary."""
    seen = set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        if getattr(error, "sqlstate", None) == "53300":
            return True
        if type(error).__name__ == "TooManyConnectionsError":
            return True
        if type(error).__name__ == "ProtocolViolationError":
            return "no more connections allowed (max_client_conn)" in str(error)
        if isinstance(error, (ConnectionError, TimeoutError)):
            return True
        error = getattr(error, "orig", None) or error.__cause__
    return False


class GuardedEngine:
    """Duck-typed async Engine boundary shared by containers and raw queue I/O."""

    def __init__(self, engine, *, connect_timeout=None, retry_budget=None):
        if isinstance(engine, GuardedEngine):
            engine = engine.raw_engine
        self.raw_engine = engine
        self.gate = get_database_gate(str(engine.url))
        self.connect_timeout = float(
            connect_timeout or os.getenv("ABIE_DB_CONNECT_TIMEOUT", "10")
        )
        self.retry_budget = float(
            retry_budget
            if retry_budget is not None
            else os.getenv("ABIE_DB_CONNECT_RETRY_BUDGET", "30")
        )
        if self.connect_timeout <= 0 or self.retry_budget < 0:
            raise ValueError("Invalid database acquisition deadlines")
        # Several wrappers can share an Engine; listeners must not double count.
        sync = engine.sync_engine
        if not getattr(sync, "_abie_connection_metrics", False):
            sync._abie_connection_metrics = True
            event.listen(
                sync,
                "connect",
                lambda *_: self.gate.connection_event("connect"),
            )
            event.listen(
                sync, "close", lambda *_: self.gate.connection_event("close")
            )
            event.listen(
                sync,
                "checkout",
                lambda *_: self.gate.connection_event("checkout"),
            )
            event.listen(
                sync,
                "checkin",
                lambda *_: self.gate.connection_event("checkin"),
            )
            event.listen(
                sync,
                "invalidate",
                lambda *_: self.gate.connection_event("invalidate"),
            )

    def __getattr__(self, name):
        return getattr(self.raw_engine, name)

    @asynccontextmanager
    async def connect(self, *, control: bool = False):
        # Raw queue I/O also checks leases before touching PostgreSQL.
        # Lazy import keeps the DB-resilience feature independently usable.
        # await checkpoint_locks()
        started = monotonic()
        deadline = started + self.retry_budget
        attempt = 0
        while True:
            # Waiting after rejection holds neither a permit nor a connection.
            try:
                async with self.gate.operation(control=control):
                    connection = None
                    try:
                        remaining = max(0.001, deadline - monotonic())
                        async with asyncio.timeout(
                                min(self.connect_timeout, remaining)
                                if self.retry_budget
                                else self.connect_timeout
                        ):
                            connection = await self.raw_engine.connect()
                    except Exception as exc:
                        self.gate.connection_event("acquire_error")
                        if (
                                not transient_connect_error(exc)
                                or monotonic() >= deadline
                        ):
                            raise
                        retry_error = exc
                    else:
                        # yield is deliberately OUTSIDE the retryable connect try.
                        try:
                            yield connection
                        finally:
                            await connection.close()
                        return
                attempt += 1
                self.gate.connection_event("acquire_retry")
                delay = min(
                    5.0, 0.5 * 2 ** min(attempt - 1, 4)
                ) * random.uniform(0.8, 1.2)
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise retry_error
                await asyncio.sleep(min(delay, remaining))
            except asyncio.CancelledError:
                raise

    @asynccontextmanager
    async def begin(self, *, control: bool = False):
        async with self.connect(control=control) as connection:
            async with connection.begin():
                yield connection
