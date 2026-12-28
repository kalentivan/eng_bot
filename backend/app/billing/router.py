from datetime import UTC, datetime
from urllib.parse import parse_qsl, urlparse
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse

from backend.app.billing.repository import PaymentFilter
from backend.app.billing.robokassa import InvalidNotification, Robokassa
from backend.app.billing.schemas import BillingStatus, OrderInput, OrderView, Plan
from backend.app.billing.service import PLANS
from backend.app.core.dependencies import CurrentUser, ServicesDep, WebUser
from backend.app.core.errors import NotFound
from backend.app.core.logging import logger

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/status", response_model=BillingStatus, summary="Доступ и срок подписки")
async def status(request: Request, user: CurrentUser, services: ServicesDep):
    settings = request.app.state.settings
    result = await services.billing.status(user.id)
    channel = request.state.auth_channel
    web = (
        channel == "web"
        and request.headers.get("host") == urlparse(settings.billing_web_origin).netloc
    )
    dev = channel == "dev" and settings.dev_auth and settings.billing_test_mode
    result.can_purchase = result.enabled and (web or dev) and Robokassa(settings).configured
    return result


@router.get("/plans", response_model=list[Plan], summary="Тарифы отдельного сайта")
async def plans(user: WebUser):
    return list(PLANS.values())


def order_view(order, gateway):
    checkout = gateway.checkout_url(order) if order.status == "pending" else None
    return OrderView(
        id=order.id,
        plan_code=order.plan_code,
        amount_kopecks=order.amount_kopecks,
        status=order.status,
        checkout_url=checkout,
        created_at=order.created_at,
        paid_at=order.paid_at,
    )


@router.post("/orders", response_model=OrderView, summary="Создание счёта на отдельном сайте")
async def create_order(request: Request, body: OrderInput, user: WebUser, services: ServicesDep):
    gateway = Robokassa(request.app.state.settings)
    if not gateway.configured:
        raise NotFound("Оплата ещё не подключена")
    order = await services.billing.order(user.id, body.request_id, body.plan_code)
    return order_view(order, gateway)


@router.get("/orders/{order_id}", response_model=OrderView, summary="Состояние своего счёта")
async def get_order(request: Request, order_id: UUID, user: WebUser, services: ServicesDep):
    order = await services.billing.repository.get_item(PaymentFilter(id=order_id, user_id=user.id))
    if order is None:
        raise NotFound("Счёт не найден")
    return order_view(order, Robokassa(request.app.state.settings))


@router.post(
    "/robokassa/result", response_class=PlainTextResponse, summary="Подтверждение платежа Robokassa"
)
async def result_url(request: Request, services: ServicesDep):
    if request.headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded":
        raise HTTPException(415, "Неподдерживаемый формат")
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 16_384:
            raise HTTPException(413, "Уведомление слишком большое")
    try:
        pairs = parse_qsl(
            raw.decode("utf-8"), strict_parsing=True, keep_blank_values=True, max_num_fields=50
        )
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate")
        gateway = Robokassa(request.app.state.settings)
        invoice, amount = gateway.verify_result(fields)
    except (InvalidNotification, ValueError, UnicodeError) as exc:
        raise HTTPException(400, "Недействительное уведомление платежа") from exc
    # Только подписанное серверное уведомление может открыть доступ.
    await services.billing.repository.settle(invoice, amount, gateway.test_mode, datetime.now(UTC))
    logger.bind(invoice_id=invoice, amount_kopecks=amount, test_mode=gateway.test_mode).info(
        "Подтверждение платежа обработано"
    )
    return PlainTextResponse(f"OK{invoice}")
