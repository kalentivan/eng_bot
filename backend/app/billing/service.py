from calendar import monthrange
from datetime import UTC, datetime, timedelta
from uuid import UUID

from backend.app.billing.repository import PaymentRepository
from backend.app.billing.schemas import BillingStatus, Plan

PLANS = {
    plan.code: plan
    for plan in (
        Plan(code="month", title="1 месяц", months=1, amount_kopecks=39_000),
        Plan(code="two_months", title="2 месяца", months=2, amount_kopecks=68_000),
        Plan(code="year", title="1 год", months=12, amount_kopecks=390_000),
    )
}


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def add_months(value: datetime, months: int) -> datetime:
    """Календарные месяцы; если даты нет в новом месяце, берём его последний день."""
    year, month = divmod(value.year * 12 + value.month - 1 + months, 12)
    return value.replace(
        year=year, month=month + 1, day=min(value.day, monthrange(year, month + 1)[1])
    )


class BillingService:
    def __init__(self, repository: PaymentRepository, enabled: bool, test_mode: bool):
        self.repository = repository
        self.enabled = enabled
        self.test_mode = test_mode

    async def status(self, user_id: UUID, now: datetime | None = None) -> BillingStatus:
        if not self.enabled:
            return BillingStatus(enabled=False, allowed=True, state="disabled")
        now = now or datetime.now(UTC)
        trial, payments = await self.repository.ledger(user_id, now, self.test_mode)
        trial_end = utc(trial) + timedelta(days=7)
        until = trial_end
        for payment in payments:
            if payment.paid_at is not None:
                until = add_months(max(until, utc(payment.paid_at)), payment.months)
        state = "expired" if now >= until else "paid" if payments else "trial"
        return BillingStatus(
            enabled=True,
            allowed=now < until,
            state=state,
            trial_ends_at=trial_end,
            access_until=until,
        )

    async def order(self, user_id: UUID, request_id: UUID, code: str):
        from backend.app.core.errors import NotFound

        if not self.enabled or code not in PLANS:
            raise NotFound("Тариф недоступен")
        # Покупка до окончания пробного периода не отнимает бесплатные дни.
        await self.status(user_id)
        return await self.repository.reserve(
            user_id, request_id, PLANS[code], datetime.now(UTC), self.test_mode
        )
