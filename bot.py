"""نقطه ورود ربات؛ حالت اجرا از RUN_MODE در فایل .env خوانده می‌شود."""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any, Awaitable, Callable

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramNetworkError
from aiogram.types import TelegramObject, Update
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web

import db
from config import Config, ConfigError, load_config
from handlers import setup_routers
from handlers.admin import BanMiddleware
from handlers.chat import ChatMiddleware
from handlers.onboarding import RegistrationMiddleware

logger = logging.getLogger(__name__)


def describe_media(update: Update) -> str:
    """شناسهٔ فایل‌هایی را که تلگرام برای عکس/ویدیو/سایر رسانه‌ها داده برمی‌گرداند."""
    message = update.message or update.edited_message
    if message is None:
        return ""

    media = None
    kind = None
    if message.photo:
        media = message.photo[-1]
        kind = "photo"
    elif message.video:
        media = message.video
        kind = "video"
    elif message.animation:
        media = message.animation
        kind = "animation"
    elif message.video_note:
        media = message.video_note
        kind = "video_note"
    elif message.document:
        media = message.document
        kind = "document"
    elif message.audio:
        media = message.audio
        kind = "audio"
    elif message.voice:
        media = message.voice
        kind = "voice"
    elif message.sticker:
        media = message.sticker
        kind = "sticker"

    if media is None:
        return ""

    parts = [
        f"media={kind}",
        f"file_id={media.file_id}",
        f"file_unique_id={media.file_unique_id}",
    ]
    file_size = getattr(media, "file_size", None)
    if file_size is not None:
        parts.append(f"file_size={file_size}")
    return " " + " ".join(parts)


async def log_update_type(
    handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
    event: TelegramObject,
    data: dict[str, Any],
) -> Any:
    """نوع هر آپدیت را لاگ می‌کند تا معلوم شود تلگرام چه چیزی فرستاده است."""
    update = event if isinstance(event, Update) else data.get("event_update")
    if update is not None:
        logger.info(
            "update type=%s id=%s%s",
            update.event_type,
            update.update_id,
            describe_media(update),
        )
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug("update payload=%s", update.model_dump_json(exclude_none=True))
    else:
        logger.info("update type=%s", type(event).__name__)
    return await handler(event, data)


def create_dispatcher(config: Config) -> Dispatcher:
    dp = Dispatcher()
    dp["config"] = config  # در دسترس هندلرها به‌عنوان آرگومان config
    dp.update.outer_middleware(log_update_type)
    dp.message.outer_middleware(BanMiddleware())
    dp.message.outer_middleware(RegistrationMiddleware())
    dp.message.outer_middleware(ChatMiddleware())
    dp.include_router(setup_routers())

    if config.run_mode == "webhook":

        async def on_startup(bot: Bot) -> None:
            await bot.set_webhook(
                url=config.webhook_url,
                secret_token=config.webhook_secret or None,
                drop_pending_updates=config.drop_pending_updates,
                allowed_updates=dp.resolve_used_update_types(),
            )
            logger.info(
                "Webhook set: %s (allowed_updates=%s)",
                config.webhook_url,
                ",".join(dp.resolve_used_update_types()),
            )

        async def on_shutdown(bot: Bot) -> None:
            await bot.delete_webhook(drop_pending_updates=config.drop_pending_updates)
            logger.info("Webhook removed")

        dp.startup.register(on_startup)
        dp.shutdown.register(on_shutdown)

    return dp


async def run_polling(bot: Bot, dp: Dispatcher, config: Config) -> None:
    try:
        await bot.delete_webhook(drop_pending_updates=config.drop_pending_updates)
        allowed_updates = dp.resolve_used_update_types()
        logger.info(
            "Starting bot in polling mode (allowed_updates=%s)",
            ",".join(allowed_updates),
        )
        await dp.start_polling(bot, allowed_updates=allowed_updates)
    finally:
        await bot.session.close()


def run_webhook(bot: Bot, dp: Dispatcher, config: Config) -> None:
    app = web.Application()
    SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=config.webhook_secret or None,
    ).register(app, path=config.webhook_path)
    setup_application(app, dp, bot=bot)

    logger.info(
        "Starting webhook server on %s:%s (path: %s)", config.host, config.port, config.webhook_path
    )
    web.run_app(app, host=config.host, port=config.port, print=None)


def create_bot(config: Config) -> Bot:
    session = AiohttpSession(proxy=config.proxy_url) if config.proxy_url else None
    if config.proxy_url:
        logger.info("Using proxy: %s", config.proxy_url)
    return Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        session=session,
    )


def main() -> None:
    logging.basicConfig(
        level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").strip().upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    try:
        config = load_config()
    except ConfigError as exc:
        raise SystemExit(f"خطا در تنظیمات: {exc}") from exc

    try:
        asyncio.run(db.init_db())
    except Exception as exc:
        raise SystemExit(f"خطا در آماده‌سازی دیتابیس ({db.DB_PATH}): {exc}") from exc

    logger.info("Database ready: %s", db.DB_PATH)

    bot = create_bot(config)
    dp = create_dispatcher(config)

    if config.run_mode == "webhook":
        run_webhook(bot, dp, config)
        return

    try:
        asyncio.run(run_polling(bot, dp, config))
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped")
    except TelegramNetworkError as exc:
        raise SystemExit(
            "خطای شبکه: به api.telegram.org دسترسی نداریم.\n"
            "اگر در ایران هستید، Telegram API فیلتر است. یکی از این دو کار را بکنید:\n"
            "  ۱) VPN سیستمی را روشن کنید.\n"
            "  ۲) در .env مقدار PROXY_URL را روی پروکسی محلی خود بگذارید، "
            "مثلاً PROXY_URL=socks5://127.0.0.1:10808\n"
            f"جزئیات: {exc}"
        ) from exc


if __name__ == "__main__":
    main()
