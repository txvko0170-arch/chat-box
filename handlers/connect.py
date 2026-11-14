from __future__ import annotations

import logging
from typing import Any

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import CallbackQuery, Message

import db
from handlers.chat import CHAT_STARTED_TEXT
from keyboards import (
    BTN_CONNECT,
    chat_keyboard,
    CB_TARGET_BOY,
    CB_TARGET_FILTERED,
    CB_TARGET_GIRL,
    CB_TARGET_RANDOM,
    connect_target_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="connect")

CHOOSE_TARGET_TEXT = (
    "🔗 اتصال به یک فرد ناشناس\n\n"
    "به چه کسی می‌خوای وصل بشی؟\n"
    "یکی از گزینه‌های زیر را انتخاب کن:"
)

TARGET_LABELS = {
    CB_TARGET_RANDOM: "جست و جوی تصادفی",
    CB_TARGET_GIRL: "جست و جوی دختر",
    CB_TARGET_BOY: "جست و جوی پسر",
    CB_TARGET_FILTERED: "جست و جوی فیلتر شده",
}

# فیلتر هر دکمه → مقدار ذخیره‌شده در دیتابیس
SEARCH_FILTERS = {
    CB_TARGET_RANDOM: db.FILTER_RANDOM,
    CB_TARGET_GIRL: db.FILTER_GIRL,
    CB_TARGET_BOY: db.FILTER_BOY,
}

SEARCHING_TEXTS = {
    db.FILTER_RANDOM: "🔎 در صف انتظار هستی…\nهر وقت کاربر مناسبی پیدا شود بهت خبر می‌دهم.",
    db.FILTER_GIRL: "👧 در صف انتظار دخترها هستی…\nهر وقت یکی پیدا شود بهت خبر می‌دهم.",
    db.FILTER_BOY: "👦 در صف انتظار پسرها هستی…\nهر وقت یکی پیدا شود بهت خبر می‌دهم.",
}

ALREADY_CHATTING_TEXT = "الان در حال چت هستی. اول آن گفتگو را تمام کن."

FILTERED_TEXT = (
    "🔍 جست و جوی فیلتر شده\n\n"
    "این بخش به‌زودی فعال می‌شود."
)


def profile_summary(profile: dict[str, Any]) -> str:
    """خلاصهٔ کوتاه یک کاربر برای پیام اتصال."""
    parts = [f"👤 نام: {profile['name'] or 'ناشناس'}"]

    details = []
    if profile.get("age"):
        details.append(f"🎂 {profile['age']} ساله")
    if profile.get("city"):
        details.append(f"🏙 {profile['city']}")
    if details:
        parts.append(" | ".join(details))

    parts.append(f"🆔 /{profile['user_id']}")
    return "\n".join(parts)


@router.message(F.text == BTN_CONNECT)
async def handle_connect(message: Message) -> None:
    await message.answer(CHOOSE_TARGET_TEXT, reply_markup=connect_target_keyboard())


async def notify_peer(bot: Any, peer_id: int, text: str) -> None:
    try:
        await bot.send_message(peer_id, text, reply_markup=chat_keyboard())
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.info("ارسال پیام اتصال به %s ناموفق بود", peer_id)


@router.callback_query(F.data.in_(TARGET_LABELS))
async def handle_target_choice(callback: CallbackQuery) -> None:
    if not callback.from_user:
        await callback.answer()
        return

    label = TARGET_LABELS[callback.data]

    if callback.data == CB_TARGET_FILTERED:
        await callback.answer()
        if callback.message:
            await callback.message.edit_text(
                f"{CHOOSE_TARGET_TEXT}\n\n<b>{label}</b>\n\n"
                "این بخش به‌زودی به صف انتظار وصل می‌شود.",
                reply_markup=connect_target_keyboard(),
            )
        return

    user = await db.get_user(callback.from_user.id)
    if user and user["state"] == db.STATE_CHATTING:
        await callback.answer(ALREADY_CHATTING_TEXT, show_alert=True)
        return

    search_filter = SEARCH_FILTERS[callback.data]
    partner_id = await db.join_search(callback.from_user.id, search_filter)
    await callback.answer()

    if callback.message:
        await callback.message.edit_text(f"<b>{label}</b>")

    if partner_id is None:
        if callback.message:
            await callback.message.answer(SEARCHING_TEXTS[search_filter])
        return

    seeker = await db.get_profile(callback.from_user.id)
    partner = await db.get_profile(partner_id)
    if seeker is None or partner is None:
        return

    if callback.message:
        await callback.message.answer(
            CHAT_STARTED_TEXT.format(summary=profile_summary(partner)),
            reply_markup=chat_keyboard(),
        )
    await notify_peer(
        callback.bot,
        partner_id,
        CHAT_STARTED_TEXT.format(summary=profile_summary(seeker)),
    )
