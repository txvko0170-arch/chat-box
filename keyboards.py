"""کیبوردهای ربات"""

from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

BTN_CONNECT = "🔗 اتصال به یک فرد ناشناس"
BTN_SHARE = "📤 اشتراک"
BTN_SETTINGS = "⚙️ تنظیمات"
BTN_HELP = "❓ راهنما"

CB_TARGET_RANDOM = "connect:random"
CB_TARGET_GIRL = "connect:girl"
CB_TARGET_BOY = "connect:boy"
CB_TARGET_FILTERED = "connect:filtered"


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


def connect_target_keyboard() -> InlineKeyboardMarkup:
    """انتخاب نوع فردی که کاربر می‌خواهد به آن وصل شود."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎲 جست و جوی تصادفی", callback_data=CB_TARGET_RANDOM)],
            [InlineKeyboardButton(text="👧 جست و جوی دختر", callback_data=CB_TARGET_GIRL)],
            [InlineKeyboardButton(text="👦 جست و جوی پسر", callback_data=CB_TARGET_BOY)],
            [InlineKeyboardButton(text="🔍 جست و جوی فیلتر شده", callback_data=CB_TARGET_FILTERED)],
        ]
    )
