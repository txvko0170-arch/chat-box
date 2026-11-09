from __future__ import annotations

from urllib.parse import quote

from aiogram import F, Router
from aiogram.types import Message

from keyboards import BTN_CONNECT, BTN_HELP, BTN_SETTINGS, BTN_SHARE

router = Router(name="menu")

CONNECT_TEXT = (
    "🔗 اتصال به یک فرد ناشناس\n\n"
    "این بخش به‌زودی فعال می‌شود؛ آن‌وقت با یک کلیک به یک کاربر ناشناس وصل می‌شوی."
)

SETTINGS_TEXT = (
    "⚙️ تنظیمات\n\n"
    "این بخش به‌زودی فعال می‌شود.\n"
    "اینجا می‌تونی اعلان‌ها، حریم خصوصی و اطلاعات حساب را مدیریت کنی."
)

HELP_TEXT = (
    "❓ راهنما\n\n"
    "این ربات برای چت و سرگرمی است و به تو کمک می‌کند با افراد ناشناس صحبت کنی.\n\n"
    "• «اتصال به یک فرد ناشناس»: شروع گفتگو با یک کاربر تصادفی\n"
    "• «اشتراک»: گرفتن لینک ربات برای فرستادن به دوستان\n"
    "• «تنظیمات»: تغییر تنظیمات حساب و اعلان‌ها\n\n"
    "برای برگشتن به این منو هر وقت خواستی دستور /start را بفرست."
)


@router.message(F.text == BTN_CONNECT)
async def handle_connect(message: Message) -> None:
    await message.answer(CONNECT_TEXT)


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


@router.message(F.text == BTN_SETTINGS)
async def handle_settings(message: Message) -> None:
    await message.answer(SETTINGS_TEXT)


@router.message(F.text == BTN_HELP)
async def handle_help(message: Message) -> None:
    await message.answer(HELP_TEXT)
