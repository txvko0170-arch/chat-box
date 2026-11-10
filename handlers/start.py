from __future__ import annotations

import logging

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

import db
from handlers.onboarding import GENDER_PROMPT, NAME_PROMPT
from keyboards import gender_keyboard, main_menu_keyboard

logger = logging.getLogger(__name__)

router = Router(name="start")

WELCOME_TEXT = (
    "سلام {name} 👋\n\n"
    "به ربات چت و سرگرمی خوش آمدی.\n"
    "اینجا می‌تونی با آدم‌های ناشناس هم‌صحبت بشی و سرگرم بشی.\n\n"
    "برای شروع یکی از دکمه‌های پایین صفحه را انتخاب کن."
)


async def save_profile_photo(message: Message, user_id: int) -> None:
    """شناسهٔ بزرگ‌ترین عکس پروفایل کاربر را ذخیره می‌کند (اگر وجود داشته باشد)."""
    photos = await message.bot.get_user_profile_photos(user_id, limit=1)
    if not photos.photos:
        return
    await db.set_profile_photo(user_id, photos.photos[0][-1].file_id)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    user = message.from_user
    name = user.first_name if user else "دوست"

    needs_gender = needs_name = False
    if user:
        try:
            profile = await db.get_or_create_user(user.id, name=user.first_name)
            needs_gender = not profile["gender"]
            needs_name = not needs_gender and not profile["name_confirmed"]
            if needs_name and profile["state"] != db.STATE_ASK_NAME:
                await db.set_state(user.id, db.STATE_ASK_NAME)
            await save_profile_photo(message, user.id)
        except Exception:  # ذخیره‌سازی نباید مانع پاسخ به کاربر شود
            logger.exception("ذخیرهٔ اطلاعات کاربر %s در دیتابیس ناموفق بود", user.id)

    await message.answer(WELCOME_TEXT.format(name=name), reply_markup=main_menu_keyboard())

    if needs_gender:
        await message.answer(GENDER_PROMPT, reply_markup=gender_keyboard())
    elif needs_name:
        await message.answer(NAME_PROMPT)
