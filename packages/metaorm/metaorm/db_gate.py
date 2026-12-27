from __future__ import annotations

import asyncio
import os
import time
from contextlib import asynccontextmanager
from uuid6 import uuid7



class DatabaseGate:
    """Process-wide admission gate for application DB transactions."""

    def __init__(self) -> None:
        self._condition = asyncio.Condition()
        self._active: set[str] = set()
        self._paused = False
        self._service = os.getenv("ABIE_SERVICE_NAME", "unknown")
        self._queries = 0
        self._waiting = 0
        self.operation_limit = max(1, int(os.getenv("ABIE_DB_OPERATION_LIMIT", "1000")))
        self.max_waiters = max(1, int(os.getenv("ABIE_DB_MAX_WAITERS", "200")))
        self.acquire_timeout = max(0.01, float(os.getenv("ABIE_DB_ACQUIRE_TIMEOUT", "30")))
        self._ordinary: set[str] = set()
        self._controls: set[str] = set()
        self._connection_events: dict[str, int] = {}
        self.participant_id = os.getenv("HOSTNAME") or f"process-{os.getpid()}"

    def configure(self, service: str) -> None:
        if service:
            self._service = str(service)

    def query_started(self) -> float:
        self._queries += 1
        return time.perf_counter()

    def query_finished(self, started: float) -> None:
        self._queries = max(0, self._queries - 1)

    async def pause(self) -> None:
        async with self._condition:
            self._paused = True
            while self._active:
                await self._condition.wait()

    async def resume(self) -> None:
        async with self._condition:
            self._paused = False
            self._condition.notify_all()

    @asynccontextmanager
    async def operation(self, *, control: bool = False):
        """Finite admission queue; one reserved control connection avoids leader deadlock."""
        operation_id = str(uuid7())
        async with self._condition:
            def blocked():
                return self._paused or (len(self._controls) >= 1 if control
                                        else len(self._ordinary) >= self.operation_limit)

            if blocked():
                if self._waiting >= self.max_waiters:
                    raise DatabaseAdmissionError("Database admission queue is full")
                self._waiting += 1
                try:
                    async with asyncio.timeout(self.acquire_timeout):
                        while blocked():
                            await self._condition.wait()
                except TimeoutError as exc:
                    raise DatabaseAdmissionError("Database admission deadline exceeded") from exc
                finally:
                    self._waiting = max(0, self._waiting - 1)
            self._active.add(operation_id)
            (self._controls if control else self._ordinary).add(operation_id)
        try:
            yield operation_id
        finally:
            async with self._condition:
                self._active.discard(operation_id)
                self._ordinary.discard(operation_id)
                self._controls.discard(operation_id)
                self._condition.notify_all()

    def connection_event(self, name: str) -> None:
        self._connection_events[name] = self._connection_events.get(name, 0) + 1

    def snapshot(self) -> dict:
        """Local counters are not PostgreSQL backend or PgBouncer client counts."""
        return {"participant": self.participant_id, "service": self._service,
                "active_operations": len(self._ordinary), "control_operations": len(self._controls),
                "waiting_operations": self._waiting, "operation_limit": self.operation_limit,
                "max_waiters": self.max_waiters, "paused": self._paused,
                "connection_events": dict(self._connection_events),
                "connections_open": max(0, self._connection_events.get("connect", 0)
                                        - self._connection_events.get("close", 0)),
                "connections_checked_out": max(0, self._connection_events.get("checkout", 0)
                                               - self._connection_events.get("checkin", 0))}



_gate: DatabaseGate | None = None
_target_gates: dict[tuple[int, str], DatabaseGate] = {}


class DatabaseAdmissionError(TimeoutError):
    """The bounded process admission queue could not accept an operation."""


def get_database_gate(target: str | None = None) -> DatabaseGate:
    if target is not None:
        # Credentials stay in the private key and never enter telemetry/logs.
        try:
            loop_id = id(asyncio.get_running_loop())
        except RuntimeError:
            loop_id = 0
        key = (loop_id, target)
        if key not in _target_gates:
            _target_gates[key] = DatabaseGate()
        return _target_gates[key]
    global _gate
    if _gate is None:
        _gate = DatabaseGate()
    return _gate
