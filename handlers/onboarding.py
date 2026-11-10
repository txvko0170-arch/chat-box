"""مرحلهٔ آشنایی: گرفتن جنسیت و نام از کاربر.

هر پیامی که کاربر می‌فرستد یک‌بار از میدل‌ور زیر رد می‌شود. ترتیب بررسی:

1. اگر کاربر در حال چت است (`state == chatting`)، پیامش بدون تغییر رد می‌شود.
2. اگر `state == ask-name` باشد، همین پیام به‌عنوان نام بررسی می‌شود.
3. اگر جنسیت ثبت نشده باشد، دو دکمهٔ شیشه‌ای پسر/دختر فرستاده می‌شود.
4. اگر نام تأیید‌نشده باشد، `state` روی `ask-name` می‌رود و نام خواسته می‌شود.
5. در غیر این صورت پیام به هندلرهای عادی می‌رسد.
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

router = Router(name="onboarding")

MAX_NAME_LENGTH = 10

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

NAME_PROMPT = (
    "اسمت رو برام بنویس ✍️\n\n"
    f"اسم باید حداکثر {MAX_NAME_LENGTH} حرف باشد و با / شروع نشود."
)

NAME_INVALID_TEXT = (
    "اسمی که ارسال کرده قابل قبول نیست ❌\n\n"
    f"اسم رو بدون / و با حداکثر {MAX_NAME_LENGTH} حرف دوباره بفرست."
)

NAME_SAVED_TEXT = "اسم تو ثبت شد: <b>{name}</b> ✅"


class OnboardingMiddleware(BaseMiddleware):
    """کاربر را قدم‌به‌قدم تا تکمیل جنسیت و نام هدایت می‌کند."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        user = event.from_user
        # /start باید همیشه اجرا شود تا کاربر ساخته شود و خوش‌آمد ببیند.
        text = (event.text or "").strip()
        command = text.split(maxsplit=1)[0].split("@")[0].lower() if text else ""
        if user is None or user.is_bot or command == "/start":
            return await handler(event, data)

        try:
            profile = await db.get_or_create_user(user.id, name=user.first_name)
        except Exception:  # خطای دیتابیس نباید ربات را از کار بیندازد
            logger.exception("خواندن پروفایل کاربر %s ناموفق بود", user.id)
            return await handler(event, data)

        if profile["state"] == db.STATE_CHATTING:
            return await handler(event, data)

        if profile["state"] == db.STATE_ASK_NAME:
            await self._handle_name(event, user, profile)
            return None

        if not profile["gender"]:
            await event.answer(GENDER_PROMPT, reply_markup=gender_keyboard())
            return None

        if not profile["name_confirmed"]:
            await db.set_state(user.id, db.STATE_ASK_NAME)
            await event.answer(NAME_PROMPT)
            return None

        return await handler(event, data)

    async def _handle_name(self, event: Message, user: Any, profile: dict[str, Any]) -> None:
        """نامی که کاربر در حالت ask-name فرستاده را بررسی و ذخیره می‌کند."""
        name = " ".join((event.text or "").split())

        if not name or name.startswith("/") or len(name) > MAX_NAME_LENGTH:
            await event.answer(NAME_INVALID_TEXT)
            return

        await db.set_name(user.id, name)
        logger.info("نام کاربر %s ثبت شد: %s", user.id, name)
        await event.answer(
            NAME_SAVED_TEXT.format(name=name), reply_markup=main_menu_keyboard()
        )


@router.callback_query(F.data.in_(GENDER_LABELS))
async def handle_gender_choice(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    user = callback.from_user
    await db.get_or_create_user(user.id, name=user.first_name)
    profile = await db.update_user(user.id, gender=GENDER_VALUES[callback.data])
    label = GENDER_LABELS[callback.data]
    logger.info("جنسیت کاربر %s ثبت شد: %s", user.id, GENDER_VALUES[callback.data])

    await callback.answer("ثبت شد ✅")
    await callback.message.edit_text(f"جنسیت تو ثبت شد: <b>{label}</b> ✅")

    if profile and not profile["name_confirmed"]:
        await db.set_state(user.id, db.STATE_ASK_NAME)
        await callback.message.answer(NAME_PROMPT)
        return

    await callback.message.answer(
        "از منوی زیر ادامه بده 👇", reply_markup=main_menu_keyboard()
    )
