from __future__ import annotations

import logging

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

import db
import thumbnails
from config import Config
from handlers.onboarding import ask_next_step
from keyboards import main_menu_keyboard

logger = logging.getLogger(__name__)

router = Router(name="start")

WELCOME_TEXT = (
    "سلام {name} 👋\n\n"
    "به ربات چت و سرگرمی خوش آمدی.\n"
    "اینجا می‌تونی با آدم‌های ناشناس هم‌صحبت بشی و سرگرم بشی.\n\n"
    "برای شروع یکی از دکمه‌های پایین صفحه را انتخاب کن."
)


async def save_profile_photo(message: Message, user_id: int, config: Config) -> None:
    """شناسهٔ بزرگ‌ترین عکس پروفایل کاربر را ذخیره می‌کند (اگر وجود داشته باشد)."""
    photos = await message.bot.get_user_profile_photos(user_id, limit=1)
    if not photos.photos:
        return
    sizes = photos.photos[0]
    await db.set_profile_photo(user_id, sizes[-1].file_id)
    # همان لحظه نسخهٔ کوچک عکس را برای thumbnail لیست کشویی آماده می‌کنیم.
    thumbnails.prepare(message.bot, config, sizes[-1].file_id, sizes[0].file_id)


@router.message(CommandStart())
async def cmd_start(message: Message, config: Config) -> None:
    user = message.from_user
    name = user.first_name if user else "دوست"

    profile = None
    if user:
        try:
            profile = await db.get_or_create_user(user.id)
            await save_profile_photo(message, user.id, config)
        except Exception:  # ذخیره‌سازی نباید مانع پاسخ به کاربر شود
            logger.exception("ذخیرهٔ اطلاعات کاربر %s در دیتابیس ناموفق بود", user.id)

    await message.answer(WELCOME_TEXT.format(name=name), reply_markup=main_menu_keyboard())

    if user and profile and not profile["registration"]:
        await ask_next_step(message, user.id, profile)
