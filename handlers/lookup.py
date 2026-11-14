"""نمایش پروفایل با شناسهٔ هشت‌حرفی ربات.

کاربر با فرستادن ``/Ab3dE9xY`` پروفایل صاحب آن شناسه را می‌بیند.
"""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message

import db
from handlers.menu import profile_text

logger = logging.getLogger(__name__)

router = Router(name="lookup")

PROFILE_ID_PATTERN = r"^/[A-Za-z0-9]{8}$"

PROFILE_NOT_FOUND_TEXT = (
    "کاربری با این شناسه پیدا نشد ❌\n"
    "شناسه باید ۸ حرف یا رقم باشد و بعد از / بیاید."
)


@router.message(F.text.regexp(PROFILE_ID_PATTERN))
async def handle_profile_by_id(message: Message) -> None:
    public_id = (message.text or "").strip()[1:]
    profile = await db.get_user_by_user_id(public_id)

    if profile is None:
        await message.answer(PROFILE_NOT_FOUND_TEXT)
        return

    text = profile_text(profile, title="👤 پروفایل")
    photo = profile.get("profile_photo_id")
    if photo:
        try:
            await message.answer_photo(photo=photo, caption=text)
            return
        except TelegramBadRequest:
            logger.warning("ارسال عکس پروفایل شناسه %s ناموفق بود", public_id)

    await message.answer(text)
