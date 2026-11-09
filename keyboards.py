"""کیبوردهای ربات"""

from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_CONNECT = "🔗 اتصال به یک فرد ناشناس"
BTN_SHARE = "📤 اشتراک"
BTN_SETTINGS = "⚙️ تنظیمات"
BTN_HELP = "❓ راهنما"


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    """کیبورد اصلی که همیشه پایین صفحه نمایش داده می‌شود."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_CONNECT)],
            [KeyboardButton(text=BTN_SHARE), KeyboardButton(text=BTN_SETTINGS)],
            [KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
        input_field_placeholder="یک گزینه را انتخاب کنید…",
    )
