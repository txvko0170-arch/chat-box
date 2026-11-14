from __future__ import annotations

import logging
from typing import Any
from urllib.parse import quote

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message

import db
from keyboards import (
    BTN_HELP,
    BTN_SETTINGS,
    BTN_SETTINGS_BACK,
    BTN_SETTINGS_EDIT,
    BTN_EDIT_BACK,
    BTN_SETTINGS_FOLLOWERS,
    BTN_SETTINGS_FOLLOWING,
    BTN_SETTINGS_LIKES,
    BTN_SHARE,
    edit_profile_keyboard,
    main_menu_keyboard,
    settings_menu_keyboard,
)
from handlers.profile_edit import EDIT_MENU_TEXT

logger = logging.getLogger(__name__)

router = Router(name="menu")

SUBSCRIPTION_LABELS = {
    db.SUBSCRIPTION_FREE: "رایگان",
    db.SUBSCRIPTION_PREMIUM: "ویژه",
}

SETTINGS_LISTS = {
    BTN_SETTINGS_FOLLOWERS: (BTN_SETTINGS_FOLLOWERS, db.followers),
    BTN_SETTINGS_FOLLOWING: (BTN_SETTINGS_FOLLOWING, db.following),
    BTN_SETTINGS_LIKES: (BTN_SETTINGS_LIKES, db.likers),
}



HELP_TEXT = (
    "❓ راهنما\n\n"
    "این ربات برای چت و سرگرمی است و به تو کمک می‌کند با افراد ناشناس صحبت کنی.\n\n"
    "• «اتصال به یک فرد ناشناس»: شروع گفتگو با یک کاربر تصادفی\n"
    "• «اشتراک»: گرفتن لینک ربات برای فرستادن به دوستان\n"
    "• «تنظیمات»: تغییر تنظیمات حساب و اعلان‌ها\n\n"
    "برای برگشتن به این منو هر وقت خواستی دستور /start را بفرست."
)


@router.message(F.text == BTN_SHARE)
async def handle_share(message: Message) -> None:
    bot_info = await message.bot.me()
    if not bot_info.username:
        await message.answer("لینک اشتراک در دسترس نیست. کمی بعد دوباره تلاش کن.")
        return

    link = f"https://t.me/{bot_info.username}"
    share_link = f"https://t.me/share/url?url={quote(link, safe='')}&text={quote('بیا با هم چت کنیم!', safe='')}"
    await message.answer(
        "📤 اشتراک\n\n"
        f"لینک ربات:\n{link}\n\n"
        f"برای فرستادن به دوستانت از این لینک استفاده کن:\n{share_link}"
    )


def profile_text(profile: dict[str, Any], title: str = "⚙️ تنظیمات") -> str:
    """اطلاعات پروفایل به ترتیب خواسته‌شده."""

    def value(key: str) -> Any:
        item = profile.get(key)
        return item if item not in (None, "") else "—"

    status = profile.get("subscription_status")
    return (
        f"{title}\n\n"
        f"👤 نام: {value('name')}\n"
        f"🎂 سن: {value('age')}\n"
        f"🗺 استان: {value('province')}\n"
        f"🏙 شهر: {value('city')}\n"
        f"🪙 سکه: {profile.get('coins', 0)}\n"
        f"💎 اشتراک: {SUBSCRIPTION_LABELS.get(status, status or '—')}\n"
        f"👥 دنبال‌کنندگان: {profile.get('followers', 0)}\n"
        f"➡️ دنبال‌شده‌ها: {profile.get('following', 0)}\n"
        f"❤️ لایک‌ها: {profile.get('likes_received', 0)}\n\n"
        f"🆔 شناسه: /{profile.get('user_id') or '—'}"
    )


@router.message(F.text == BTN_SETTINGS)
async def handle_settings(message: Message) -> None:
    user = message.from_user
    profile = await db.get_profile(user.id) if user else None
    if not profile:
        await message.answer("پروفایلت پیدا نشد. یک‌بار /start را بفرست.")
        return

    text = profile_text(profile)
    photo = profile.get("profile_photo_id")
    if photo:
        try:
            await message.answer_photo(
                photo=photo, caption=text, reply_markup=settings_menu_keyboard()
            )
            return
        except TelegramBadRequest:
            logger.warning("ارسال عکس پروفایل کاربر %s ناموفق بود", user.id)

    await message.answer(text, reply_markup=settings_menu_keyboard())


@router.message(F.text.in_(SETTINGS_LISTS))
async def handle_settings_list(message: Message) -> None:
    if not message.from_user:
        return

    title, loader = SETTINGS_LISTS[message.text]
    user_ids = await loader(message.from_user.id)
    names = await db.get_names(user_ids)

    if not user_ids:
        await message.answer(f"{title}\n\nهنوز کسی اینجا نیست.")
        return

    lines = [
        f"{index}. {names.get(user_id) or f'کاربر {user_id}'}"
        for index, user_id in enumerate(user_ids, 1)
    ]
    await message.answer(f"{title} ({len(user_ids)})\n\n" + "\n".join(lines))


@router.message(F.text == BTN_SETTINGS_EDIT)
async def handle_settings_edit(message: Message) -> None:
    await message.answer(EDIT_MENU_TEXT, reply_markup=edit_profile_keyboard())


@router.message(F.text == BTN_EDIT_BACK)
async def handle_edit_back(message: Message) -> None:
    """بازگشت از منوی تغییر پروفایل به کارت تنظیمات."""
    await handle_settings(message)


@router.message(F.text == BTN_SETTINGS_BACK)
async def handle_settings_back(message: Message) -> None:
    await message.answer("منوی اصلی 👇", reply_markup=main_menu_keyboard())


@router.message(F.text == BTN_HELP)
async def handle_help(message: Message) -> None:
    await message.answer(HELP_TEXT)
