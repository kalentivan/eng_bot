from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

PlanCode = Literal["month", "two_months", "year"]


class Plan(BaseModel):
    code: PlanCode
    title: str
    months: int
    amount_kopecks: int
    currency: Literal["RUB"] = "RUB"


class BillingStatus(BaseModel):
    enabled: bool
    allowed: bool
    state: Literal["disabled", "trial", "paid", "expired"]
    trial_ends_at: datetime | None = None
    access_until: datetime | None = None
    can_purchase: bool = False


class OrderInput(BaseModel):
    plan_code: PlanCode
    request_id: UUID


class OrderView(BaseModel):
    id: UUID
    plan_code: str
    amount_kopecks: int
    status: Literal["pending", "paid", "refunded"]
    checkout_url: str | None = None
    created_at: datetime
    paid_at: datetime | None = None
