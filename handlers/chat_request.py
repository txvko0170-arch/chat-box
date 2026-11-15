"""درخواست چت مستقیم از پروفایل یک کاربر.

کاربر از کارت پروفایل، «💬 درخواست چت» را می‌زند؛ نفر مقابل پیام درخواست با
دکمه‌های «✅ قبول» و «❌ رد» می‌گیرد و با قبول شدن، بدون صف به هم وصل می‌شوند.
کاربری که وسط چت است نه می‌تواند درخواست بفرستد و نه درخواست بگیرد.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import CallbackQuery

import db
from handlers.chat import CHAT_STARTED_TEXT
from handlers.connect import profile_summary
from keyboards import (
    CB_CHAT_REQUEST_ACCEPT_PREFIX,
    CB_CHAT_REQUEST_PREFIX,
    CB_CHAT_REQUEST_REJECT_PREFIX,
    chat_keyboard,
    chat_request_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="chat_request")

# هر درخواست دو دقیقه اعتبار دارد و به هر کاربر هم دو دقیقه یک بار.
REQUEST_TTL_SECONDS = 120
REQUEST_COOLDOWN_SECONDS = 120

# زمان‌سنج انقضای هر درخواست؛ کلید: (فرستنده، گیرنده).
_request_timers: dict[tuple[int, int], asyncio.Task[None]] = {}

SENDER_BUSY_TEXT = "الان وسط چت هستی؛ اول چت را قطع کن."

TARGET_BUSY_TEXT = "این کاربر الان وسط چت است؛ بعداً امتحان کن."

SELF_REQUEST_TEXT = "به خودت نمی‌توانی درخواست چت بدهی."

BLOCKED_TEXT = "امکان درخواست چت نیست؛ یکی از طرفین دیگری را بلاک کرده است."

REQUEST_SENT_TEXT = "درخواست چت فرستاده شد ✅ اگر قبول کند بهت خبر می‌دهم."

REQUEST_FAILED_TEXT = (
    "نتوانستم درخواست را بفرستم؛ احتمالاً کاربر ربات را بسته یا بلاک کرده است."
)

INCOMING_REQUEST_TEXT = (
    "💬 {name} می‌خواهد با تو چت کند.\n"
    "🆔 /{user_id}\n\n"
    "قبول می‌کنی؟"
)

ACCEPTED_TEXT = "✅ {name} درخواست چتت را قبول کرد؛ وصل شدی!"

REJECTED_TEXT = "❌ {name} درخواست چتت را رد کرد."

JOIN_FAILED_TEXT = "امکان وصل شدن نبود؛ احتمالاً یکی از شما وسط یک چت دیگر است."

ALREADY_CHATTING_TEXT = "الان وسط چت هستی؛ اول چت را قطع کن."

NOT_AVAILABLE_TEXT = "این کاربر الان وسط چت است."

NO_ACTIVE_REQUEST_TEXT = "این درخواست دیگر معتبر نیست."

COOLDOWN_TEXT = (
    "همین چند لحظه پیش به این کاربر درخواست دادی. "
    "برای هر کاربر فقط هر دو دقیقه یک بار می‌شود درخواست فرستاد (\u200f{seconds} ثانیه دیگر)."
)

EXPIRED_REQUEST_TEXT = "⌛ این درخواست منقضی شده؛ از طرف مقابل بخواه دوباره بفرستد."

EXPIRED_MESSAGE_TEXT = "⌛ این درخواست بعد از دو دقیقه منقضی شد."

EXPIRED_SENDER_TEXT = "⌛ درخواست چتت به {name} بعد از دو دقیقه منقضی شد."

REQUEST_USED_TEXT = "این درخواست قبلاً پاسخ داده شده است."


def _cancel_request_timer(sender_id: int, target_id: int) -> None:
    task = _request_timers.pop((sender_id, target_id), None)
    if task is not None and not task.done():
        task.cancel()


def _schedule_request_expiry(
    bot: Any, sender_id: int, target_id: int, chat_id: int, message_id: int, sender_name: str
) -> None:
    """بعد از دو دقیقه دکمه‌های درخواست را برمی‌دارد."""
    _cancel_request_timer(sender_id, target_id)
    _request_timers[(sender_id, target_id)] = asyncio.create_task(
        _expire_request(bot, sender_id, target_id, chat_id, message_id, sender_name)
    )


async def _expire_request(
    bot: Any, sender_id: int, target_id: int, chat_id: int, message_id: int, sender_name: str
) -> None:
    try:
        await asyncio.sleep(REQUEST_TTL_SECONDS)
    except asyncio.CancelledError:
        return

    _request_timers.pop((sender_id, target_id), None)

    row = await db.get_chat_request(sender_id, target_id)
    if row is None or row["age"] < REQUEST_TTL_SECONDS:
        return

    await db.delete_chat_request(sender_id, target_id)

    try:
        await bot.edit_message_text(
            EXPIRED_MESSAGE_TEXT, chat_id=chat_id, message_id=message_id
        )
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.debug("تغییر پیام درخواست منقضی‌شده ممکن نشد")

    try:
        await bot.send_message(
            sender_id, EXPIRED_SENDER_TEXT.format(name=sender_name or "کاربر")
        )
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.debug("اطلاع انقضای درخواست به %s نرسید", sender_id)


def _parse_target(callback: CallbackQuery, prefix: str) -> int | None:
    data = callback.data or ""
    raw = data.removeprefix(prefix)
    return int(raw) if raw.isdigit() else None


async def _drop_buttons(callback: CallbackQuery) -> None:
    if callback.message is None:
        return
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        logger.debug("حذف دکمه‌های درخواست چت ممکن نشد")


@router.callback_query(F.data.startswith(CB_CHAT_REQUEST_PREFIX))
async def handle_chat_request(callback: CallbackQuery) -> None:
    if callback.from_user is None:
        await callback.answer()
        return

    target_id = _parse_target(callback, CB_CHAT_REQUEST_PREFIX)
    if target_id is None:
        await callback.answer(NO_ACTIVE_REQUEST_TEXT, show_alert=True)
        return

    sender = await db.get_user(callback.from_user.id)
    if sender is None:
        await callback.answer(NO_ACTIVE_REQUEST_TEXT, show_alert=True)
        return

    if sender["state"] == db.STATE_CHATTING:
        await callback.answer(SENDER_BUSY_TEXT, show_alert=True)
        return

    if target_id == callback.from_user.id:
        await callback.answer(SELF_REQUEST_TEXT, show_alert=True)
        return

    target = await db.get_profile(target_id)
    if target is None:
        await callback.answer(NO_ACTIVE_REQUEST_TEXT, show_alert=True)
        return

    if target["state"] == db.STATE_CHATTING:
        await callback.answer(TARGET_BUSY_TEXT, show_alert=True)
        return

    if await db.is_blocked_either(callback.from_user.id, target_id):
        await callback.answer(BLOCKED_TEXT, show_alert=True)
        return

    existing = await db.get_chat_request(callback.from_user.id, target_id)
    if existing is not None and existing["age"] < REQUEST_COOLDOWN_SECONDS:
        remaining = max(1, REQUEST_COOLDOWN_SECONDS - int(existing["age"]))
        await callback.answer(
            COOLDOWN_TEXT.format(seconds=remaining), show_alert=True
        )
        return

    sender_name = sender["name"] or "یک کاربر"
    try:
        sent = await callback.bot.send_message(
            target_id,
            INCOMING_REQUEST_TEXT.format(
                name=sender_name,
                user_id=sender["user_id"],
            ),
            reply_markup=chat_request_keyboard(callback.from_user.id),
        )
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.info("ارسال درخواست چت از %s ناموفق بود", callback.from_user.id)
        await callback.answer(REQUEST_FAILED_TEXT, show_alert=True)
        return

    await db.save_chat_request(callback.from_user.id, target_id)
    _schedule_request_expiry(
        callback.bot,
        callback.from_user.id,
        target_id,
        target_id,
        sent.message_id,
        sender_name,
    )

    await callback.answer(REQUEST_SENT_TEXT, show_alert=True)


@router.callback_query(F.data.startswith(CB_CHAT_REQUEST_ACCEPT_PREFIX))
async def handle_chat_request_accept(callback: CallbackQuery) -> None:
    if callback.from_user is None:
        await callback.answer()
        return

    sender_id = _parse_target(callback, CB_CHAT_REQUEST_ACCEPT_PREFIX)
    if sender_id is None:
        await callback.answer(NO_ACTIVE_REQUEST_TEXT, show_alert=True)
        return

    me = await db.get_user(callback.from_user.id)
    if me is None:
        await callback.answer(NO_ACTIVE_REQUEST_TEXT, show_alert=True)
        return

    if me["state"] == db.STATE_CHATTING:
        await callback.answer(ALREADY_CHATTING_TEXT, show_alert=True)
        return

    request_row = await db.get_chat_request(sender_id, callback.from_user.id)
    if request_row is None:
        await callback.answer(REQUEST_USED_TEXT, show_alert=True)
        await _drop_buttons(callback)
        return

    if request_row["age"] > REQUEST_TTL_SECONDS:
        _cancel_request_timer(sender_id, callback.from_user.id)
        await db.delete_chat_request(sender_id, callback.from_user.id)
        await callback.answer(EXPIRED_REQUEST_TEXT, show_alert=True)
        await _drop_buttons(callback)
        return

    sender = await db.get_profile(sender_id)
    if sender is None:
        await callback.answer(NO_ACTIVE_REQUEST_TEXT, show_alert=True)
        await _drop_buttons(callback)
        return

    if sender["state"] == db.STATE_CHATTING:
        await callback.answer(NOT_AVAILABLE_TEXT, show_alert=True)
        await _drop_buttons(callback)
        return

    if await db.is_blocked_either(callback.from_user.id, sender_id):
        await callback.answer(BLOCKED_TEXT, show_alert=True)
        await _drop_buttons(callback)
        return

    if not await db.start_chat(callback.from_user.id, sender_id):
        await callback.answer(JOIN_FAILED_TEXT, show_alert=True)
        await _drop_buttons(callback)
        return

    _cancel_request_timer(sender_id, callback.from_user.id)
    await db.delete_chat_request(sender_id, callback.from_user.id)

    await callback.answer("وصل شدی 🎉")
    await _drop_buttons(callback)

    await callback.message.answer(
        CHAT_STARTED_TEXT.format(summary=profile_summary(sender)),
        reply_markup=chat_keyboard(),
    )
    await callback.bot.send_message(
        sender_id,
        ACCEPTED_TEXT.format(name=me["name"] or "کاربر")
        + "\n\n"
        + CHAT_STARTED_TEXT.format(summary=profile_summary(me)),
        reply_markup=chat_keyboard(),
    )


@router.callback_query(F.data.startswith(CB_CHAT_REQUEST_REJECT_PREFIX))
async def handle_chat_request_reject(callback: CallbackQuery) -> None:
    if callback.from_user is None:
        await callback.answer()
        return

    sender_id = _parse_target(callback, CB_CHAT_REQUEST_REJECT_PREFIX)
    if sender_id is None:
        await callback.answer(NO_ACTIVE_REQUEST_TEXT, show_alert=True)
        return

    me = await db.get_user(callback.from_user.id)
    _cancel_request_timer(sender_id, callback.from_user.id)
    await db.delete_chat_request(sender_id, callback.from_user.id)
    await _drop_buttons(callback)
    await callback.answer("درخواست رد شد ❌")

    try:
        await callback.bot.send_message(
            sender_id,
            REJECTED_TEXT.format(name=(me["name"] if me else None) or "کاربر"),
        )
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.info("اطلاع رد درخواست به %s نرسید", sender_id)
