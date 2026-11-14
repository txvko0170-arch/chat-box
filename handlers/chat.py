"""چت ناشناس بین دو کاربر.

تا وقتی `state` کاربر `chatting` است، میدل‌ور زیر جلوی رسیدن پیامش به بقیهٔ
هندلرها را می‌گیرد: هر پیام برای هم‌صحبت کپی می‌شود، دکمهٔ «مشاهده پروفایل»
اطلاعات او را نشان می‌دهد و «قطع چت» گفتگو را برای هر دو طرف تمام می‌کند.
همین باعث می‌شود کاربر وسط چت نتواند وارد تنظیمات یا بقیهٔ بخش‌ها شود.
"""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import Message, TelegramObject

import db
from handlers.menu import profile_text
from keyboards import BTN_CHAT_PROFILE, BTN_END_CHAT, chat_keyboard, main_menu_keyboard

logger = logging.getLogger(__name__)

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
            await self._end_chat(event, user.id)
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
        photo = partner.get("profile_photo_id")
        if photo:
            try:
                await event.answer_photo(photo=photo, caption=text)
                return
            except TelegramBadRequest:
                logger.info("ارسال عکس پروفایل هم‌صحبت %s ناموفق بود", partner_id)
        await event.answer(text)

    async def _end_chat(self, event: Message, telegram_id: int) -> None:
        partner_id = await db.end_chat(telegram_id)
        await event.answer(CHAT_ENDED_TEXT, reply_markup=main_menu_keyboard())
        if partner_id is None:
            return
        try:
            await event.bot.send_message(
                partner_id, CHAT_ENDED_BY_PEER_TEXT, reply_markup=main_menu_keyboard()
            )
        except (TelegramForbiddenError, TelegramBadRequest):
            logger.info("اطلاع قطع چت به %s نرسید", partner_id)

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
