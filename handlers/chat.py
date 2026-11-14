"""چت ناشناس بین دو کاربر.

تا وقتی `state` کاربر `chatting` است، میدل‌ور زیر جلوی رسیدن پیامش به بقیهٔ
هندلرها را می‌گیرد: هر پیام برای هم‌صحبت کپی می‌شود، دکمهٔ «مشاهده پروفایل»
اطلاعات او را نشان می‌دهد و «قطع چت» گفتگو را برای هر دو طرف تمام می‌کند.
همین باعث می‌شود کاربر وسط چت نتواند وارد تنظیمات یا بقیهٔ بخش‌ها شود.
"""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import CallbackQuery, Message, TelegramObject

import db
from handlers.lookup import profile_actions
from handlers.menu import profile_text
from keyboards import (
    BTN_CHAT_PROFILE,
    BTN_END_CHAT,
    CB_CHAT_END_CANCEL,
    CB_CHAT_END_CONFIRM,
    chat_keyboard,
    end_chat_confirm_keyboard,
    main_menu_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="chat")

CHAT_STARTED_TEXT = (
    "🎉 وصل شدی!\n\n"
    "{summary}\n\n"
    "سلام کن و شروع کن. هر پیامی بفرستی برای همین نفر می‌رود."
)

NO_PARTNER_TEXT = "چت فعالی نداری. از منو یک گفتگوی جدید شروع کن."

PARTNER_GONE_TEXT = "طرف مقابل در دسترس نیست؛ چت قطع شد."

CHAT_ENDED_TEXT = "🔌 چت قطع شد. از منو یک گفتگوی جدید شروع کن."

CHAT_ENDED_BY_PEER_TEXT = "طرف مقابل چت را قطع کرد."

RELAY_FAILED_TEXT = "پیامت نرسید؛ احتمالاً طرف مقابل ربات را بسته است."

END_CHAT_CONFIRM_TEXT = (
    "🤔 مطمئنی می‌خواهی چت را قطع کنی؟\n\n"
    "اگر بله را بزنی گفتگو برای هر دو طرف تمام می‌شود."
)

CHAT_KEPT_TEXT = "چت ادامه دارد ✅"

NO_ACTIVE_CHAT_TEXT = "چت فعالی نداری."


async def send_chat_keyboard(message: Message) -> None:
    await message.answer(
        "در حال چت هستی. هر پیامی بفرستی برای هم‌صحبتت می‌رود.",
        reply_markup=chat_keyboard(),
    )


class ChatMiddleware(BaseMiddleware):
    """پیام‌های کاربر در حال چت را به هم‌صحبتش می‌رساند."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        user = event.from_user
        if user is None or user.is_bot:
            return await handler(event, data)

        profile = await db.get_user(user.id)
        if profile is None or profile["state"] != db.STATE_CHATTING:
            return await handler(event, data)

        if event.text == BTN_CHAT_PROFILE:
            await self._show_partner(event, profile)
            return None

        if event.text == BTN_END_CHAT:
            await event.answer(
                END_CHAT_CONFIRM_TEXT, reply_markup=end_chat_confirm_keyboard()
            )
            return None

        await self._relay(event, user.id, profile)
        return None

    async def _show_partner(self, event: Message, profile: dict[str, Any]) -> None:
        partner_id = profile["partner_id"]
        partner = await db.get_profile(int(partner_id)) if partner_id else None
        if partner is None:
            await db.end_chat(event.from_user.id)
            await event.answer(NO_PARTNER_TEXT, reply_markup=main_menu_keyboard())
            return

        text = profile_text(partner, title="👤 پروفایل هم‌صحبت")
        keyboard = await profile_actions(
            event.from_user.id, int(partner_id), with_dm=False
        )
        photo = partner.get("profile_photo_id")
        if photo:
            try:
                await event.answer_photo(
                    photo=photo, caption=text, reply_markup=keyboard
                )
                return
            except TelegramBadRequest:
                logger.info("ارسال عکس پروفایل هم‌صحبت %s ناموفق بود", partner_id)
        await event.answer(text, reply_markup=keyboard)

    async def _relay(self, event: Message, telegram_id: int, profile: dict[str, Any]) -> None:
        partner_id = profile["partner_id"]
        if not partner_id:
            await db.set_state(telegram_id, db.STATE_IDLE)
            await event.answer(NO_PARTNER_TEXT, reply_markup=main_menu_keyboard())
            return

        try:
            await event.bot.copy_message(
                chat_id=int(partner_id),
                from_chat_id=event.chat.id,
                message_id=event.message_id,
            )
        except (TelegramForbiddenError, TelegramBadRequest):
            logger.info("ارسال پیام %s به %s ناموفق بود", telegram_id, partner_id)
            await db.end_chat(telegram_id)
            await event.answer(PARTNER_GONE_TEXT, reply_markup=main_menu_keyboard())
            try:
                await event.bot.send_message(
                    int(partner_id), PARTNER_GONE_TEXT, reply_markup=main_menu_keyboard()
                )
            except (TelegramForbiddenError, TelegramBadRequest):
                pass


async def end_chat_and_notify(bot: Any, telegram_id: int) -> int | None:
    """چت را تمام می‌کند و به طرف مقابل هم خبر می‌دهد."""
    partner_id = await db.end_chat(telegram_id)
    if partner_id is None:
        return None
    try:
        await bot.send_message(
            int(partner_id), CHAT_ENDED_BY_PEER_TEXT, reply_markup=main_menu_keyboard()
        )
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.info("اطلاع قطع چت به %s نرسید", partner_id)
    return int(partner_id)


async def _drop_inline_keyboard(callback: CallbackQuery) -> None:
    if callback.message is None:
        return
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        logger.debug("حذف دکمه‌های تأیید قطع چت ممکن نشد")


@router.callback_query(F.data == CB_CHAT_END_CONFIRM)
async def handle_end_chat_confirm(callback: CallbackQuery) -> None:
    if callback.from_user is None:
        await callback.answer()
        return

    profile = await db.get_user(callback.from_user.id)
    if profile is None or profile["state"] != db.STATE_CHATTING:
        await callback.answer(NO_ACTIVE_CHAT_TEXT, show_alert=True)
        await _drop_inline_keyboard(callback)
        return

    await end_chat_and_notify(callback.bot, callback.from_user.id)
    await callback.answer("چت قطع شد")
    await _drop_inline_keyboard(callback)
    if callback.message:
        await callback.message.answer(
            CHAT_ENDED_TEXT, reply_markup=main_menu_keyboard()
        )


@router.callback_query(F.data == CB_CHAT_END_CANCEL)
async def handle_end_chat_cancel(callback: CallbackQuery) -> None:
    await callback.answer(CHAT_KEPT_TEXT)
    await _drop_inline_keyboard(callback)
    if callback.from_user and callback.message:
        profile = await db.get_user(callback.from_user.id)
        if profile and profile["state"] == db.STATE_CHATTING:
            await callback.message.answer(
                "در حال چت هستی. هر پیامی بفرستی برای هم‌صحبتت می‌رود.",
                reply_markup=chat_keyboard(),
            )
