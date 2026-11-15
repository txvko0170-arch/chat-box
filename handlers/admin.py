"""بخش مخفی ادمین.

فقط کسانی که شناسهٔ تلگرامشان در `ADMIN_IDS` فایل `.env` باشد با فرستادن
`/admin` وارد این بخش می‌شوند. برای هر کاربر دیگری ربات هیچ پاسخی نمی‌دهد تا
وجود این بخش لو نرود؛ به همین دلیل `/admin` از بررسی ثبت‌نام هم معاف است.
"""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message

import db
from config import Config
from keyboards import BTN_ADMIN_BACK, admin_keyboard, main_menu_keyboard

logger = logging.getLogger(__name__)

router = Router(name="admin")

ADMIN_PANEL_TEXT = (
    "🛠 پنل ادمین\n\n"
    "به بخش مدیریت خوش آمدی.\n"
    "این بخش فقط برای ادمین‌هاست و برای بقیهٔ کاربران وجود ندارد."
)

ADMIN_BACK_TEXT = "از پنل ادمین خارج شدی."


@router.message(Command("admin"))
async def handle_admin(message: Message, config: Config) -> None:
    if message.from_user is None:
        return

    if not config.is_admin(message.from_user.id):
        # بی‌صدا رد می‌شود تا هیچ نشانه‌ای از وجود این بخش نماند.
        logger.debug("درخواست /admin از کاربر غیرادمین %s نادیده گرفته شد", message.from_user.id)
        return

    logger.info("ادمین %s وارد پنل شد", message.from_user.id)
    await db.get_or_create_user(message.from_user.id)
    await db.set_state(message.from_user.id, db.STATE_ADMIN)
    await message.answer(ADMIN_PANEL_TEXT, reply_markup=admin_keyboard())


@router.message(F.text == BTN_ADMIN_BACK)
async def handle_admin_back(message: Message) -> None:
    if message.from_user is None:
        return

    await db.set_state(message.from_user.id, db.STATE_IDLE)
    await message.answer(ADMIN_BACK_TEXT, reply_markup=main_menu_keyboard())
