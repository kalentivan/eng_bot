"""Одноразовые рублёвые счета Robokassa и проверка ResultURL (SHA-256)."""

import hashlib
import hmac
import re
from decimal import Decimal
from urllib.parse import urlencode

from backend.app.billing.models import PaymentOrder
from backend.app.core.errors import NotFound


class InvalidNotification(ValueError):
    pass


class Robokassa:
    endpoint = "https://auth.robokassa.ru/Merchant/Index.aspx"

    def __init__(self, settings):
        self.merchant = settings.robokassa_merchant_login
        self.password1 = settings.robokassa_password1.get_secret_value()
        self.password2 = settings.robokassa_password2.get_secret_value()
        self.test_mode = settings.billing_test_mode

    @property
    def configured(self):
        return bool(self.merchant and self.password1 and self.password2)

    @staticmethod
    def digest(*parts: str) -> str:
        return hashlib.sha256(":".join(parts).encode("utf-8")).hexdigest()

    def checkout_url(self, order: PaymentOrder) -> str:
        if not self.configured:
            raise NotFound("Оплата ещё не подключена")
        if order.test_mode != self.test_mode:
            raise NotFound("Счёт относится к другому режиму оплаты")
        amount = f"{Decimal(order.amount_kopecks) / 100:.2f}"
        invoice = str(order.invoice_id)
        fields = {
            "MerchantLogin": self.merchant,
            "OutSum": amount,
            "InvId": invoice,
            "Description": f"Доступ English: {order.months} мес.",
            "SignatureValue": self.digest(self.merchant, amount, invoice, self.password1),
            "Culture": "ru",
        }
        if self.test_mode:
            fields["IsTest"] = "1"
        return self.endpoint + "?" + urlencode(fields)

    def verify_result(self, fields: dict[str, str]) -> tuple[int, int]:
        if not self.configured:
            raise NotFound("Оплата ещё не подключена")
        try:
            amount, invoice, signature = (
                fields[field] for field in ("OutSum", "InvId", "SignatureValue")
            )
            if (
                any(key.lower().startswith("shp_") for key in fields)
                or not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,6})?", amount)
                or not re.fullmatch(r"[1-9][0-9]{0,9}", invoice)
                or not re.fullmatch(r"[a-fA-F0-9]{64}", signature)
            ):
                raise ValueError("format")
            expected = self.digest(amount, invoice, self.password2)
            if not hmac.compare_digest(expected, signature.lower()):
                raise ValueError("signature")
            kopecks = Decimal(amount) * 100
            if kopecks != kopecks.to_integral_value() or kopecks <= 0 or int(invoice) > 2**31 - 1:
                raise ValueError("amount")
            return int(invoice), int(kopecks)
        except (ValueError, KeyError) as exc:
            raise InvalidNotification("Недействительное уведомление платежа") from exc
