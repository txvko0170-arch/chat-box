"""تعیین جنسیت کاربر.

هر پیامی که کاربر می‌فرستد یک‌بار از میدل‌ور زیر رد می‌شود: اگر کاربر در حال
چت نباشد (state != chatting) و جنسیتش در دیتابیس ثبت نشده باشد، پیامش به
هندلرهای دیگر نمی‌رسد و به‌جایش از او خواسته می‌شود جنسیتش را انتخاب کند.
"""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, F, Router
from aiogram.types import CallbackQuery, Message, TelegramObject

import db
from keyboards import (
    CB_GENDER_FEMALE,
    CB_GENDER_MALE,
    gender_keyboard,
    main_menu_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="gender")

GENDER_PROMPT = (
    "قبل از ادامه، جنسیتت رو انتخاب کن 👇\n\n"
    "برای این‌که بتوانیم افراد مناسب را به تو پیشنهاد بدهیم، لازم است بدانیم "
    "پسر هستی یا دختر."
)

GENDER_LABELS = {
    CB_GENDER_MALE: "پسر 👦",
    CB_GENDER_FEMALE: "دختر 👧",
}

# مقدار ذخیره‌شده در دیتابیس برای هر دکمه.
GENDER_VALUES = {
    CB_GENDER_MALE: "male",
    CB_GENDER_FEMALE: "female",
}


class RequireGenderMiddleware(BaseMiddleware):
    """کاربر بدون جنسیت را به مرحلهٔ انتخاب جنسیت می‌فرستد."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        user = event.from_user
        # /start باید همیشه اجرا شود تا کاربر ساخته شود و خوش‌آمد ببیند.
        command = (event.text or "").split(maxsplit=1)[0].split("@")[0].lower()
        if user is None or user.is_bot or command == "/start":
            return await handler(event, data)

        try:
            profile = await db.get_or_create_user(user.id, name=user.first_name)
        except Exception:  # خطای دیتابیس نباید ربات را از کار بیندازد
            logger.exception("خواندن پروفایل کاربر %s ناموفق بود", user.id)
            return await handler(event, data)

        if profile["state"] == db.STATE_CHATTING or profile["gender"]:
            return await handler(event, data)

        await event.answer(GENDER_PROMPT, reply_markup=gender_keyboard())
        return None


@router.callback_query(F.data.in_(GENDER_LABELS))
async def handle_gender_choice(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    user = callback.from_user
    await db.get_or_create_user(user.id, name=user.first_name)
    await db.update_user(user.id, gender=GENDER_VALUES[callback.data])
    label = GENDER_LABELS[callback.data]
    logger.info("جنسیت کاربر %s ثبت شد: %s", user.id, GENDER_VALUES[callback.data])

    await callback.answer("ثبت شد ✅")
    await callback.message.edit_text(f"جنسیت تو ثبت شد: <b>{label}</b> ✅")
    await callback.message.answer(
        "از منوی زیر ادامه بده 👇", reply_markup=main_menu_keyboard()
    )
