import secrets
from datetime import datetime
from uuid import UUID, uuid4

from metaorm import BaseRepository
from sqlalchemy import select, update

from backend.app.billing.models import PaymentOrder, PaymentOrderTable
from backend.app.billing.schemas import Plan
from backend.app.core.errors import Conflict, NotFound
from backend.app.core.persistence import IdFilter, insert_for
from backend.app.users.models import UserTable


class PaymentFilter(IdFilter):
    user_id: UUID | None = None
    invoice_id: int | None = None


class PaymentRepository(
    BaseRepository[PaymentOrder], table=PaymentOrderTable, filter_=PaymentFilter, dto=PaymentOrder
):
    async def ledger(self, user_id: UUID, now: datetime, test_mode: bool):
        async with self.transaction() as session:
            # Пробный период записывается один раз, в том числе при конкурентном входе.
            await session.exec(
                update(UserTable)
                .where(UserTable.id == user_id, UserTable.trial_started_at.is_(None))
                .values(trial_started_at=now)
            )
            result = await session.exec(
                select(UserTable.trial_started_at).where(UserTable.id == user_id)
            )
            trial = result.scalar_one()
            rows = await session.exec(
                select(PaymentOrderTable)
                .where(
                    PaymentOrderTable.user_id == user_id,
                    PaymentOrderTable.status == "paid",
                    PaymentOrderTable.test_mode == test_mode,
                )
                .order_by(PaymentOrderTable.paid_at, PaymentOrderTable.id)
            )
            return trial, [row.to_item() for row in rows.scalars().all()]

    async def reserve(
        self, user_id: UUID, request_id: UUID, plan: Plan, now: datetime, test_mode: bool
    ):
        async with self.transaction() as session:
            await session.exec(
                select(UserTable.id).where(UserTable.id == user_id).with_for_update()
            )
            for _ in range(5):
                existing = await session.exec(
                    select(PaymentOrderTable).where(
                        PaymentOrderTable.user_id == user_id,
                        PaymentOrderTable.request_id == request_id,
                    )
                )
                row = existing.scalar_one_or_none()
                if row is not None:
                    if row.plan_code != plan.code or row.test_mode != test_mode:
                        raise Conflict("Идентификатор уже использован для другого платежа")
                    return row.to_item()
                item = PaymentOrder(
                    id=uuid4(),
                    user_id=user_id,
                    request_id=request_id,
                    invoice_id=secrets.randbelow(2**31 - 1) + 1,
                    plan_code=plan.code,
                    months=plan.months,
                    amount_kopecks=plan.amount_kopecks,
                    test_mode=test_mode,
                    created_at=now,
                )
                result = await session.exec(
                    insert_for(session, PaymentOrderTable)
                    .values(item.model_dump())
                    .on_conflict_do_nothing()
                    .returning(PaymentOrderTable)
                )
                row = result.scalar_one_or_none()
                if row is not None:
                    return row.to_item()
            raise Conflict("Не удалось создать счёт, повторите запрос")

    async def settle(self, invoice_id: int, amount_kopecks: int, test_mode: bool, now: datetime):
        async with self.transaction() as session:
            result = await session.exec(
                select(PaymentOrderTable)
                .where(PaymentOrderTable.invoice_id == invoice_id)
                .with_for_update()
            )
            row = result.scalar_one_or_none()
            if row is None:
                raise NotFound("Счёт не найден")
            if row.amount_kopecks != amount_kopecks or row.test_mode != test_mode:
                raise Conflict("Сумма или режим оплаты не совпадает")
            if row.status == "pending":
                await session.exec(
                    update(PaymentOrderTable)
                    .where(PaymentOrderTable.id == row.id, PaymentOrderTable.status == "pending")
                    .values(status="paid", paid_at=now)
                )
            # Повторный ResultURL, в том числе после возврата, не продлевает подписку.

    async def refund(self, invoice_id: int, now: datetime):
        async with self.transaction() as session:
            result = await session.exec(
                select(PaymentOrderTable)
                .where(PaymentOrderTable.invoice_id == invoice_id)
                .with_for_update()
            )
            row = result.scalar_one_or_none()
            if row is None:
                raise NotFound("Счёт не найден")
            if row.status == "refunded":
                return
            if row.status != "paid":
                raise Conflict("Счёт не был оплачен")
            await session.exec(
                update(PaymentOrderTable)
                .where(PaymentOrderTable.id == row.id)
                .values(status="refunded", refunded_at=now)
            )
