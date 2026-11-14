from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import CallbackQuery, Message

import db
from handlers.chat import CHAT_STARTED_TEXT
from keyboards import (
    BTN_CONNECT,
    CB_SEARCH_CANCEL,
    CB_SEARCH_RETRY,
    CB_TARGET_BOY,
    CB_TARGET_FILTERED,
    CB_TARGET_GIRL,
    CB_TARGET_RANDOM,
    chat_keyboard,
    connect_target_keyboard,
    search_timeout_keyboard,
    searching_keyboard,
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

FILTER_LABELS = {
    db.FILTER_RANDOM: "تصادفی",
    db.FILTER_GIRL: "دختر",
    db.FILTER_BOY: "پسر",
}

SEARCHING_TEXTS = {
    db.FILTER_RANDOM: "🔎 در صف انتظار هستی…\nهر وقت کاربر مناسبی پیدا شود بهت خبر می‌دهم.",
    db.FILTER_GIRL: "👧 در صف انتظار دخترها هستی…\nهر وقت یکی پیدا شود بهت خبر می‌دهم.",
    db.FILTER_BOY: "👦 در صف انتظار پسرها هستی…\nهر وقت یکی پیدا شود بهت خبر می‌دهم.",
}

# هر جست‌وجو حداکثر این مدت در صف می‌ماند.
SEARCH_TIMEOUT_SECONDS = 120

SEARCH_TIMEOUT_TEXT = (
    "⏳ دو دقیقه توی صف ماندی و کسی با این فیلتر پیدا نشد.\n"
    "از صف بیرون آمدی. با دکمهٔ پایین می‌توانی دوباره همان جست‌وجو را بزنی."
)

SEARCH_CANCELLED_TEXT = "❌ جست و جو لغو شد. از منو یک گفتگوی جدید شروع کن."

SEARCH_NOT_ACTIVE_TEXT = "الان در صف جست‌وجو نیستی."

ALREADY_CHATTING_TEXT = "الان در حال چت هستی. اول آن گفتگو را تمام کن."

FILTERED_TEXT = (
    "🔍 جست و جوی فیلتر شده\n\n"
    "این بخش به‌زودی فعال می‌شود."
)

# زمان‌سنج هر جست‌وجو؛ کلید آن شناسهٔ تلگرام کاربر است.
_search_timers: dict[int, asyncio.Task[None]] = {}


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


def cancel_search_timer(telegram_id: int) -> None:
    task = _search_timers.pop(telegram_id, None)
    if task is not None and not task.done():
        task.cancel()


def schedule_search_timeout(bot: Any, telegram_id: int, search_filter: str) -> None:
    """بعد از دو دقیقه انتظار، کاربر را از صف بیرون می‌آورد."""
    cancel_search_timer(telegram_id)
    _search_timers[telegram_id] = asyncio.create_task(
        _search_timeout(bot, telegram_id, search_filter)
    )


async def _search_timeout(bot: Any, telegram_id: int, search_filter: str) -> None:
    try:
        await asyncio.sleep(SEARCH_TIMEOUT_SECONDS)
    except asyncio.CancelledError:
        return

    _search_timers.pop(telegram_id, None)

    user = await db.get_user(telegram_id)
    if user is None or user["state"] != db.STATE_SEARCHING:
        return

    # فیلتر حفظ می‌شود تا دکمهٔ «جست و جوی دوباره» همان جست‌وجو را تکرار کند.
    await db.leave_search(telegram_id, keep_filter=True)

    try:
        await bot.send_message(
            telegram_id,
            SEARCH_TIMEOUT_TEXT,
            reply_markup=search_timeout_keyboard(FILTER_LABELS[search_filter]),
        )
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.info("ارسال پیام پایان انتظار به %s ناموفق بود", telegram_id)


async def start_search(
    bot: Any, chat_id: int, telegram_id: int, search_filter: str
) -> None:
    """کاربر را وارد صف می‌کند و نتیجه را برایش می‌فرستد."""
    user = await db.get_user(telegram_id)
    if user and user["state"] == db.STATE_CHATTING:
        await bot.send_message(chat_id, ALREADY_CHATTING_TEXT)
        return

    partner_id = await db.join_search(telegram_id, search_filter)

    if partner_id is None:
        schedule_search_timeout(bot, telegram_id, search_filter)
        await bot.send_message(
            chat_id,
            SEARCHING_TEXTS[search_filter],
            reply_markup=searching_keyboard(),
        )
        return

    # طرف مقابل هم از صف بیرون آمده؛ زمان‌سنج او باید متوقف شود.
    cancel_search_timer(telegram_id)
    cancel_search_timer(partner_id)

    seeker = await db.get_profile(telegram_id)
    partner = await db.get_profile(partner_id)
    if seeker is None or partner is None:
        return

    await bot.send_message(
        chat_id,
        CHAT_STARTED_TEXT.format(summary=profile_summary(partner)),
        reply_markup=chat_keyboard(),
    )
    await notify_peer(
        bot,
        partner_id,
        CHAT_STARTED_TEXT.format(summary=profile_summary(seeker)),
    )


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

    await callback.answer()
    if callback.message:
        await callback.message.edit_text(f"<b>{label}</b>")
    await start_search(
        callback.bot,
        callback.from_user.id,
        callback.from_user.id,
        SEARCH_FILTERS[callback.data],
    )


@router.callback_query(F.data == CB_SEARCH_RETRY)
async def handle_search_retry(callback: CallbackQuery) -> None:
    """همان آخرین جست‌وجویی که کاربر زده بود را دوباره اجرا می‌کند."""
    if not callback.from_user:
        await callback.answer()
        return

    user = await db.get_user(callback.from_user.id)
    if user and user["state"] == db.STATE_CHATTING:
        await callback.answer(ALREADY_CHATTING_TEXT, show_alert=True)
        return

    stored = str(user["search_filter"]) if user and user["search_filter"] else ""
    search_filter = stored if stored in FILTER_LABELS else db.FILTER_RANDOM

    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            f"<b>🔁 جست و جوی {FILTER_LABELS[search_filter]}</b>"
        )
    await start_search(
        callback.bot, callback.from_user.id, callback.from_user.id, search_filter
    )


@router.callback_query(F.data == CB_SEARCH_CANCEL)
async def handle_search_cancel(callback: CallbackQuery) -> None:
    if not callback.from_user:
        await callback.answer()
        return

    user = await db.get_user(callback.from_user.id)
    if user is None or user["state"] != db.STATE_SEARCHING:
        await callback.answer(SEARCH_NOT_ACTIVE_TEXT, show_alert=True)
        return

    cancel_search_timer(callback.from_user.id)
    await db.leave_search(callback.from_user.id, keep_filter=True)

    await callback.answer("جست و جو لغو شد ❌")
    if callback.message:
        try:
            await callback.message.edit_text(
                SEARCH_CANCELLED_TEXT, reply_markup=search_timeout_keyboard(
                    FILTER_LABELS.get(str(user["search_filter"]), FILTER_LABELS[db.FILTER_RANDOM])
                )
            )
        except TelegramBadRequest:
            logger.debug("تغییر پیام صف جست‌وجو ممکن نشد")
