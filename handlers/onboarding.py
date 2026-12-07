"""ثبت‌نام کاربر: گرفتن جنسیت، سن و نام.

هر پیامی که کاربر می‌فرستد یک‌بار از میدل‌ور زیر رد می‌شود:

1. اگر کاربر در حال چت است (`state == chatting`)، پیامش بدون تغییر رد می‌شود.
2. اگر `registration` صفر باشد، ثبت‌نام ادامه پیدا می‌کند: جنسیت با دکمهٔ
   شیشه‌ای، سن با عدد ۱۰ تا ۹۹ و نام با متن. برای هر مرحله یک `state` در
   دیتابیس ثبت می‌شود (`ask-gender`، `ask-age`، `ask-name`).
3. بعد از تکمیل هر سه، `registration` یک می‌شود و کاربر به هندلرهای عادی
   می‌رسد.
"""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, F, Router
from aiogram.types import CallbackQuery, Message, TelegramObject

import db
import thumbnails
from config import Config
from keyboards import (
    CB_GENDER_FEMALE,
    CB_GENDER_MALE,
    gender_keyboard,
    main_menu_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="onboarding")

MAX_NAME_LENGTH = 10
MIN_AGE = 10
MAX_AGE = 99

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

AGE_PROMPT = (
    "سنت رو بنویس 🎂\n\n"
    f"یک عدد بین {MIN_AGE} تا {MAX_AGE} بفرست."
)

AGE_INVALID_TEXT = (
    "سنی که ارسال کرده قابل قبول نیست ❌\n\n"
    f"یک عدد بین {MIN_AGE} تا {MAX_AGE} بفرست."
)

NAME_PROMPT = (
    "اسمت رو برام بنویس ✍️\n\n"
    f"اسم باید حداکثر {MAX_NAME_LENGTH} حرف باشد و با / شروع نشود."
)

NAME_INVALID_TEXT = (
    "اسمی که ارسال کرده قابل قبول نیست ❌\n\n"
    f"اسم رو بدون / و با حداکثر {MAX_NAME_LENGTH} حرف دوباره بفرست."
)

REGISTERED_TEXT = (
    "ثبت‌نامت کامل شد ✅\n\n"
    "از این به بعد می‌تونی از ربات استفاده کنی. یکی از گزینه‌های منو را انتخاب کن."
)

PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def parse_age(text: str) -> int | None:
    """عدد سن را از متن می‌خواند (ارقام فارسی/عربی هم قبول است)."""
    digits = text.strip().translate(PERSIAN_DIGITS)
    if not digits.isdigit():
        return None
    age = int(digits)
    return age if MIN_AGE <= age <= MAX_AGE else None


async def ask_next_step(message: Message, user_id: int, profile: dict[str, Any]) -> None:
    """مرحلهٔ بعدی ثبت‌نام را می‌پرسد یا اگر همه چیز ثبت شده، ثبت‌نام را کامل می‌کند."""
    if not profile["gender"]:
        await db.set_state(user_id, db.STATE_ASK_GENDER)
        await message.answer(GENDER_PROMPT, reply_markup=gender_keyboard())
    elif profile["age"] is None:
        await db.set_state(user_id, db.STATE_ASK_AGE)
        await message.answer(AGE_PROMPT)
    elif not profile["name"]:
        await db.set_state(user_id, db.STATE_ASK_NAME)
        await message.answer(NAME_PROMPT)
    else:
        await db.update_user(user_id, registration=1, state=db.STATE_IDLE)
        await message.answer(REGISTERED_TEXT, reply_markup=main_menu_keyboard())


class RegistrationMiddleware(BaseMiddleware):
    """تا کامل‌نشدن ثبت‌نام، جلوی استفادهٔ کاربر از ربات را می‌گیرد."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        user = event.from_user
        # /start باید همیشه اجرا شود تا کاربر ساخته شود و خوش‌آمد ببیند؛
        # /admin هم معاف است تا فقط هندلر ادمین تصمیم بگیرد (و بی‌صدا بماند).
        text = (event.text or "").strip()
        command = text.split(maxsplit=1)[0].split("@")[0].lower() if text else ""
        if user is None or user.is_bot or command in ("/start", "/admin"):
            return await handler(event, data)

        try:
            profile = await db.get_or_create_user(user.id)
        except Exception:  # خطای دیتابیس نباید ربات را از کار بیندازد
            logger.exception("خواندن پروفایل کاربر %s ناموفق بود", user.id)
            return await handler(event, data)

        if profile["state"] == db.STATE_CHATTING:
            return await handler(event, data)

        if not profile["registration"]:
            if profile["state"] == db.STATE_ASK_AGE:
                await self._handle_age(event, user, profile)
            elif profile["state"] == db.STATE_ASK_NAME:
                await self._handle_name(event, user)
            else:
                await ask_next_step(event, user.id, profile)
            return None

        return await handler(event, data)

    async def _handle_age(self, event: Message, user: Any, profile: dict[str, Any]) -> None:
        age = parse_age(event.text or "")
        if age is None:
            await event.answer(AGE_INVALID_TEXT)
            return

        updated = await db.update_user(user.id, age=age)
        logger.info("سن کاربر %s ثبت شد: %s", user.id, age)
        await ask_next_step(event, user.id, updated or profile)

    async def _handle_name(self, event: Message, user: Any) -> None:
        name = " ".join((event.text or "").split())

        if not name or name.startswith("/") or len(name) > MAX_NAME_LENGTH:
            await event.answer(NAME_INVALID_TEXT)
            return

        await db.set_name(user.id, name)
        await db.update_user(user.id, registration=1)
        logger.info("ثبت‌نام کاربر %s کامل شد: %s", user.id, name)
        await event.answer(REGISTERED_TEXT, reply_markup=main_menu_keyboard())


@router.callback_query(F.data.in_(GENDER_LABELS))
async def handle_gender_choice(callback: CallbackQuery, config: Config) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return

    user = callback.from_user
    await db.get_or_create_user(user.id)

    # همان لحظهٔ انتخاب جنسیت، عکس پیش‌فرض همان جنسیت در پروفایل ذخیره می‌شود.
    gender = GENDER_VALUES[callback.data]
    avatar = config.default_avatar(gender)
    fields: dict[str, Any] = {"gender": gender}
    if avatar:
        fields["profile_photo_id"] = avatar
    else:
        logger.warning("عکس پیش‌فرض جنسیت %s در .env تنظیم نشده است", gender)

    profile = await db.update_user(user.id, **fields)
    if avatar:
        # عکس پیش‌فرض را همان حالا برای نمایش در لیست کشویی آپلود می‌کنیم.
        thumbnails.prepare(callback.bot, config, avatar)
    label = GENDER_LABELS[callback.data]
    logger.info("جنسیت کاربر %s ثبت شد: %s", user.id, gender)

    await callback.answer("ثبت شد ✅")
    await callback.message.edit_text(
        f"جنسیت تو ثبت شد: <b>{label}</b> ✅",
        reply_markup=None,
    )

    if profile and not profile["registration"]:
        await ask_next_step(callback.message, user.id, profile)
        return

    await callback.message.answer(
        "از منوی زیر ادامه بده 👇", reply_markup=main_menu_keyboard()
    )
