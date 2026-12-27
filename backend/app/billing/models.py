from datetime import datetime
from typing import ClassVar, Literal
from uuid import UUID

from metaorm import Field
from sqlalchemy import DateTime, UniqueConstraint

from backend.app.core.persistence import DTO, EntityTable


class PaymentOrder(DTO):
    user_id: UUID
    request_id: UUID
    invoice_id: int
    plan_code: str
    months: int
    amount_kopecks: int
    test_mode: bool
    status: Literal["pending", "paid", "refunded"] = "pending"
    created_at: datetime
    paid_at: datetime | None = None
    refunded_at: datetime | None = None


class PaymentOrderTable(EntityTable[PaymentOrder], table=True):
    __tablename__ = "payment_orders"
    __table_args__ = (UniqueConstraint("user_id", "request_id"),)
    dto_type: ClassVar = PaymentOrder
    user_id: UUID = Field(foreign_key="users.id", index=True)
    request_id: UUID
    invoice_id: int = Field(unique=True)
    plan_code: str = Field(max_length=16)
    months: int
    amount_kopecks: int
    test_mode: bool
    status: str = Field(max_length=16)
    created_at: datetime = Field(sa_type=DateTime(timezone=True))
    paid_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    refunded_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
