"""درخواست چت مستقیم از پروفایل یک کاربر.

کاربر از کارت پروفایل، «💬 درخواست چت» را می‌زند؛ نفر مقابل پیام درخواست با
دکمه‌های «✅ قبول» و «❌ رد» می‌گیرد و با قبول شدن، بدون صف به هم وصل می‌شوند.
کاربری که وسط چت است نه می‌تواند درخواست بفرستد و نه درخواست بگیرد.
"""

from __future__ import annotations

import logging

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

    try:
        await callback.bot.send_message(
            target_id,
            INCOMING_REQUEST_TEXT.format(
                name=sender["name"] or "یک کاربر",
                user_id=sender["user_id"],
            ),
            reply_markup=chat_request_keyboard(callback.from_user.id),
        )
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.info("ارسال درخواست چت از %s ناموفق بود", callback.from_user.id)
        await callback.answer(REQUEST_FAILED_TEXT, show_alert=True)
        return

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
    await _drop_buttons(callback)
    await callback.answer("درخواست رد شد ❌")

    try:
        await callback.bot.send_message(
            sender_id,
            REJECTED_TEXT.format(name=(me["name"] if me else None) or "کاربر"),
        )
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.info("اطلاع رد درخواست به %s نرسید", sender_id)
