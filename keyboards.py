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

CB_GENDER_MALE = "gender:male"
CB_GENDER_FEMALE = "gender:female"

BTN_SETTINGS_FOLLOWERS = "👥 دنبال‌کننده‌ها"
BTN_SETTINGS_FOLLOWING = "➡️ دنبال‌شده‌ها"
BTN_SETTINGS_LIKES = "❤️ لایک‌ها"
BTN_SETTINGS_EDIT = "✏️ تغییر پروفایل"
BTN_SETTINGS_BACK = "🔙 بازگشت به منو"

BTN_EDIT_NAME = "✏️ تغییر نام"
BTN_EDIT_AGE = "🎂 تغییر سن"
BTN_EDIT_PROVINCE = "🗺 تغییر استان"
BTN_EDIT_CITY = "🏙 تغییر شهر"
BTN_EDIT_BACK = "🔙 بازگشت به تنظیمات"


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


def gender_keyboard() -> InlineKeyboardMarkup:
    """دو دکمهٔ شیشه‌ای برای تعیین جنسیت."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="👦 پسر", callback_data=CB_GENDER_MALE),
                InlineKeyboardButton(text="👧 دختر", callback_data=CB_GENDER_FEMALE),
            ]
        ]
    )


def settings_menu_keyboard() -> ReplyKeyboardMarkup:
    """منوی تنظیمات با دکمه‌های پایین صفحه."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=BTN_SETTINGS_FOLLOWERS),
                KeyboardButton(text=BTN_SETTINGS_FOLLOWING),
            ],
            [KeyboardButton(text=BTN_SETTINGS_LIKES), KeyboardButton(text=BTN_SETTINGS_EDIT)],
            [KeyboardButton(text=BTN_SETTINGS_BACK)],
        ],
        resize_keyboard=True,
        input_field_placeholder="یک گزینه را انتخاب کنید…",
    )


# ۳۱ استان ایران؛ ترتیب آن با اندیس داخل callback_data یکی است.
IRAN_PROVINCES = [
    "آذربایجان شرقی",
    "آذربایجان غربی",
    "اردبیل",
    "اصفهان",
    "البرز",
    "ایلام",
    "بوشهر",
    "تهران",
    "چهارمحال و بختیاری",
    "خراسان جنوبی",
    "خراسان رضوی",
    "خراسان شمالی",
    "خوزستان",
    "زنجان",
    "سمنان",
    "سیستان و بلوچستان",
    "فارس",
    "قزوین",
    "قم",
    "کردستان",
    "کرمان",
    "کرمانشاه",
    "کهگیلویه و بویراحمد",
    "گلستان",
    "گیلان",
    "لرستان",
    "مازندران",
    "مرکزی",
    "هرمزگان",
    "همدان",
    "یزد",
]

CB_PROVINCE_PREFIX = "province:"


def provinces_keyboard() -> InlineKeyboardMarkup:
    """دکمه‌های شیشه‌ای همهٔ استان‌های ایران (دو ستون)."""
    buttons = [
        InlineKeyboardButton(text=name, callback_data=f"{CB_PROVINCE_PREFIX}{index}")
        for index, name in enumerate(IRAN_PROVINCES)
    ]
    rows = [buttons[index : index + 2] for index in range(0, len(buttons), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def edit_profile_keyboard() -> ReplyKeyboardMarkup:
    """منوی تغییر پروفایل."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_EDIT_NAME), KeyboardButton(text=BTN_EDIT_AGE)],
            [KeyboardButton(text=BTN_EDIT_PROVINCE), KeyboardButton(text=BTN_EDIT_CITY)],
            [KeyboardButton(text=BTN_EDIT_BACK)],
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
