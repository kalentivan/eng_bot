"""Адаптер Telegram: запускает Mini App и использует общие сервисы backend."""

import asyncio
from urllib.parse import urlparse

from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from backend.app.core.config import Settings
from backend.app.core.logging import configure_logging, logger
from backend.app.core.persistence import create_container
from backend.app.core.services import Services


async def main():
    settings = Settings()
    configure_logging(
        "bot",
        level=settings.log_level,
        log_format=settings.log_format,
        health_log_mode=settings.health_log_mode,
    )
    token = settings.telegram_bot_token.get_secret_value()
    if not token:
        logger.info("Бот отключён: TELEGRAM_BOT_TOKEN не задан")
        return
    url = urlparse(settings.webapp_url)
    if url.scheme != "https" or not url.netloc:
        raise ValueError("Для Telegram Mini App требуется HTTPS в WEBAPP_URL")
    container = create_container(settings.database_url)
    services = Services(
        container,
        billing_enabled=settings.billing_enabled,
        billing_test_mode=settings.billing_test_mode,
    )
    router = Router()

    @router.message(CommandStart())
    async def start(message: Message):
        if message.chat.type != "private" or message.from_user is None:
            return
        user = message.from_user
        account = await services.users.telegram(user.id, user.full_name)
        logger.bind(user_id=account.id).info("Пользователь открыл бота")
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="Открыть тренажёр", web_app=WebAppInfo(url=settings.webapp_url)
                    )
                ]
            ]
        )
        await message.answer("Привет! Изучайте английский в удобном темпе.", reply_markup=keyboard)

    @router.message(Command("subscription"))
    async def subscription(message: Message):
        if message.chat.type != "private" or message.from_user is None:
            return
        user = message.from_user
        account = await services.users.telegram(user.id, user.full_name)
        status = await services.billing.status(account.id)
        if not status.enabled:
            await message.answer("Тренажёр пока доступен бесплатно.")
            return
        until = status.access_until.strftime("%d.%m.%Y") if status.access_until else "—"
        if status.allowed:
            text = "Пробный период" if status.state == "trial" else "Подписка активна"
            await message.answer(f"{text}. Доступ до {until} (UTC).")
        else:
            await message.answer("Срок доступа истёк. Ваши результаты сохранены.")

    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    try:
        async with Bot(token) as bot:
            logger.info("Telegram-бот запущен")
            await dispatcher.start_polling(bot)
    finally:
        logger.info("Telegram-бот завершает работу")
        await container.close()


if __name__ == "__main__":
    asyncio.run(main())
