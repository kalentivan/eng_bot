"""Учёт подтверждённого полного возврата; не инициирует перевод в кассе."""

import argparse
import asyncio
from datetime import UTC, datetime

from backend.app.billing.repository import PaymentRepository
from backend.app.core.config import Settings
from backend.app.core.logging import configure_logging, logger
from backend.app.core.persistence import create_container


async def reconcile(invoice: int):
    settings = Settings()
    configure_logging("billing", level=settings.log_level, log_format=settings.log_format)
    container = create_container(settings.database_url)
    try:
        await container.get_repository(PaymentRepository).refund(invoice, datetime.now(UTC))
        logger.bind(invoice_id=invoice).info("Подтверждённый полный возврат учтён")
    finally:
        await container.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--invoice", type=int, required=True)
    parser.add_argument("--confirmed-full-refund", action="store_true", required=True)
    args = parser.parse_args()
    asyncio.run(reconcile(args.invoice))


if __name__ == "__main__":
    main()
