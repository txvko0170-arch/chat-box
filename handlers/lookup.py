"""نمایش پروفایل با شناسهٔ هشت‌حرفی ربات و تعامل با آن.

کاربر با فرستادن ``/Ab3dE9xY`` پروفایل صاحب آن شناسه را می‌بیند و اگر پروفایل
مال خودش نباشد، دکمه‌های فالو/لایک/بلاک و پیام دایرکت هم نمایش داده می‌شود.
"""

from __future__ import annotations

import logging
from typing import Any

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Filter
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

import db
from handlers.menu import profile_text
from handlers.profile_edit import MENU_BUTTONS
from keyboards import (
    CB_USER_ACTION_PREFIX,
    chat_keyboard,
    main_menu_keyboard,
    profile_actions_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="lookup")

PROFILE_ID_PATTERN = r"^/[A-Za-z0-9]{8}$"

PROFILE_NOT_FOUND_TEXT = (
    "کاربری با این شناسه پیدا نشد ❌\n"
    "شناسه باید ۸ حرف یا رقم باشد و بعد از / بیاید."
)

ACTION_NOT_FOUND_TEXT = "این پروفایل دیگر در دسترس نیست."

DM_PROMPT = (
    "✉️ پیام دایرکت\n\n"
    "متن پیامت را بنویس تا برای این کاربر فرستاده شود.\n"
    "برای لغو، یکی از دکمه‌های منو را بزن."
)

DM_CANCELLED_TEXT = "ارسال پیام لغو شد ✅"

CHAT_DM_PROMPT = (
    "✉️ پیام دایرکت\n\n"
    "متن پیامت را بنویس تا برای هم‌صحبتت فرستاده شود.\n"
    "چت قطع نمی‌شود و بعد از ارسال همین‌جا برمی‌گردی."
)

DM_BLOCKED_TEXT = "امکان ارسال پیام نیست؛ یکی از طرفین دیگری را بلاک کرده است."

DM_SENT_TEXT = "پیامت ارسال شد ✅"

DM_FAILED_TEXT = "نتوانستم پیام را برسانم؛ احتمالاً کاربر ربات را بلاک کرده یا چت را بسته است."

DM_RECEIVED_TEMPLATE = "✉️ پیام جدید از {name}\nشناسه: /{user_id}\n\n{text}"

ACTION_TOASTS = {
    "follow": "فالو شد ✅",
    "unfollow": "آنفالو شد ✅",
    "like": "لایک شد ❤️",
    "unlike": "لایک برداشته شد",
    "block": "بلاک شد 🚫",
    "unblock": "آنبلاک شد ✅",
}


async def profile_actions(
    viewer_id: int, target_id: int
) -> InlineKeyboardMarkup | None:
    """دکمه‌های تعامل؛ برای پروفایل خود کاربر چیزی برنمی‌گرداند."""
    if viewer_id == target_id:
        return None
    return profile_actions_keyboard(
        target_id,
        await db.is_following(viewer_id, target_id),
        await db.is_liking(viewer_id, target_id),
        await db.is_blocked(viewer_id, target_id),
    )


async def send_profile(
    message: Message, profile: dict[str, Any], viewer_id: int
) -> None:
    text = profile_text(profile, title="👤 پروفایل")
    keyboard = await profile_actions(viewer_id, int(profile["telegram_id"]))
    photo = profile.get("profile_photo_id")

    if photo:
        try:
            await message.answer_photo(photo=photo, caption=text, reply_markup=keyboard)
            return
        except TelegramBadRequest:
            logger.warning("ارسال عکس پروفایل %s ناموفق بود", profile["user_id"])

    await message.answer(text, reply_markup=keyboard)


@router.message(F.text.regexp(PROFILE_ID_PATTERN))
async def handle_profile_by_id(message: Message) -> None:
    public_id = (message.text or "").strip()[1:]
    found = await db.get_user_by_user_id(public_id)

    if found is None:
        await message.answer(PROFILE_NOT_FOUND_TEXT)
        return

    # شمارش دنبال‌کننده/دنبال‌شده/لایک فقط از get_profile درمی‌آید.
    profile = await db.get_profile(int(found["telegram_id"])) or found

    await send_profile(message, profile, message.from_user.id)


@router.callback_query(F.data.startswith(CB_USER_ACTION_PREFIX))
async def handle_user_action(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return

    parts = callback.data.removeprefix(CB_USER_ACTION_PREFIX).split(":")
    if len(parts) != 2 or not parts[0].isdigit():
        await callback.answer("این دکمه معتبر نیست.", show_alert=True)
        return

    target_id, action = int(parts[0]), parts[1]
    viewer_id = callback.from_user.id

    if target_id == viewer_id:
        await callback.answer("این پروفایل مال خودت است.", show_alert=True)
        return

    target = await db.get_user(target_id)
    if target is None:
        await callback.answer(ACTION_NOT_FOUND_TEXT, show_alert=True)
        return

    if action == "dm":
        if await db.is_blocked_either(viewer_id, target_id):
            await callback.answer(DM_BLOCKED_TEXT, show_alert=True)
            return

        # وسط چت نباید حالت عادی دایرکت را بگیریم، وگرنه چت قطع می‌شود.
        viewer = await db.get_user(viewer_id)
        if viewer and viewer["state"] in (
            db.STATE_CHATTING,
            db.STATE_CHAT_DM,
        ):
            await db.set_state(viewer_id, db.STATE_CHAT_DM)
            await callback.answer()
            if callback.message:
                await callback.message.answer(
                    CHAT_DM_PROMPT, reply_markup=chat_keyboard()
                )
            return

        await db.set_state(viewer_id, f"{db.STATE_DM_PREFIX}{target_id}")
        await callback.answer()
        if callback.message:
            await callback.message.answer(DM_PROMPT)
        return

    if action == "follow":
        await db.follow(viewer_id, target_id)
    elif action == "unfollow":
        await db.unfollow(viewer_id, target_id)
    elif action == "like":
        await db.like(viewer_id, target_id)
    elif action == "unlike":
        await db.unlike(viewer_id, target_id)
    elif action == "block":
        await db.block(viewer_id, target_id)
    elif action == "unblock":
        await db.unblock(viewer_id, target_id)
    else:
        await callback.answer("این دکمه معتبر نیست.", show_alert=True)
        return

    logger.info("کاربر %s عمل %s را روی %s انجام داد", viewer_id, action, target_id)
    await callback.answer(ACTION_TOASTS[action])

    if callback.message:
        keyboard = await profile_actions(viewer_id, target_id)
        try:
            await callback.message.edit_reply_markup(reply_markup=keyboard)
        except TelegramBadRequest:
            logger.debug("تغییر دکمه‌های پروفایل %s ممکن نشد", target_id)


class DirectMessageFilter(Filter):
    """فقط وقتی درست است که کاربر وسط نوشتن پیام دایرکت باشد."""

    async def __call__(self, message: Message) -> bool:
        if not message.from_user or not message.text:
            return False
        first = message.text.split(maxsplit=1)[0].split("@")[0].lower()
        if first == "/start":
            return False
        user = await db.get_user(message.from_user.id)
        return bool(user) and str(user["state"]).startswith(db.STATE_DM_PREFIX)


@router.message(DirectMessageFilter())
async def handle_direct_message(message: Message) -> None:
    if not message.from_user:
        return

    user = await db.get_user(message.from_user.id)
    if user is None:
        return

    text = (message.text or "").strip()

    if text in MENU_BUTTONS:
        await db.set_state(message.from_user.id, db.STATE_IDLE)
        await message.answer(DM_CANCELLED_TEXT, reply_markup=main_menu_keyboard())
        return

    target_raw = str(user["state"]).removeprefix(db.STATE_DM_PREFIX)
    if not target_raw.isdigit():
        await db.set_state(message.from_user.id, db.STATE_IDLE)
        await message.answer("این گفتگو منقضی شده. از پروفایل دوباره امتحان کن.")
        return

    target_id = int(target_raw)
    await db.set_state(message.from_user.id, db.STATE_IDLE)

    if await db.is_blocked_either(message.from_user.id, target_id):
        await message.answer(DM_BLOCKED_TEXT, reply_markup=main_menu_keyboard())
        return

    try:
        await message.bot.send_message(
            target_id,
            DM_RECEIVED_TEMPLATE.format(
                name=user["name"] or "یک کاربر",
                user_id=user["user_id"],
                text=text,
            ),
        )
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.info("ارسال دایرکت از %s به %s ناموفق بود", message.from_user.id, target_id)
        await message.answer(DM_FAILED_TEXT, reply_markup=main_menu_keyboard())
        return

    await message.answer(DM_SENT_TEXT, reply_markup=main_menu_keyboard())
