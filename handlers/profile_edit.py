"""تغییر پروفایل: نام، سن، استان و شهر.

با زدن «✏️ تغییر پروفایل» در تنظیمات یک منوی دیگر باز می‌شود. انتخاب هر مورد
یک `state` مخصوص خودش را در دیتابیس می‌گذارد (`edit-name`، `edit-age`، …) و
پیام بعدی کاربر به‌عنوان مقدار همان فیلد بررسی و ذخیره می‌شود.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

from aiogram import F, Router
from aiogram.filters import Filter
from aiogram.types import CallbackQuery, Message

import db
from handlers.onboarding import (
    AGE_INVALID_TEXT,
    MAX_AGE,
    MAX_NAME_LENGTH,
    MIN_AGE,
    NAME_INVALID_TEXT,
    parse_age,
)
from keyboards import (
    BTN_CONNECT,
    BTN_EDIT_AGE,
    BTN_EDIT_BACK,
    BTN_EDIT_CITY,
    BTN_EDIT_NAME,
    BTN_EDIT_PROVINCE,
    BTN_HELP,
    BTN_SETTINGS,
    BTN_SETTINGS_FOLLOWERS,
    BTN_SETTINGS_FOLLOWING,
    BTN_SETTINGS_LIKES,
    BTN_SHARE,
    CB_CITY_PREFIX,
    CB_PROVINCE_PREFIX,
    IRAN_CITIES,
    IRAN_PROVINCES,
    cities_keyboard,
    edit_profile_keyboard,
    provinces_keyboard,
    settings_menu_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="profile_edit")

MIN_PLACE_LENGTH = 2
MAX_PLACE_LENGTH = 30

EDIT_MENU_TEXT = "✏️ تغییر پروفایل\n\nکدام مورد را می‌خواهی عوض کنی؟"

PROVINCE_PROMPT = "استانت را از دکمه‌های زیر انتخاب کن 👇"

PROVINCE_TEXT_ONLY = (
    "برای استان فقط از دکمه‌های زیر انتخاب کن 👇\n"
    "وارد کردن دستی استان مجاز نیست."
)

PROVINCE_STALE_CALLBACK = "برای عوض کردن استان از منوی «✏️ تغییر پروفایل» استفاده کن."

CITY_PROMPT = "حالا شهرت را از دکمه‌های زیر انتخاب کن 👇"

CITY_TEXT_ONLY = (
    "برای شهر فقط از دکمه‌های زیر انتخاب کن 👇\n"
    "وارد کردن دستی شهر مجاز نیست."
)

CITY_STALE_CALLBACK = "برای عوض کردن شهر از منوی «✏️ تغییر پروفایل» استفاده کن."

NO_PROVINCE_TEXT = (
    "اول استان را انتخاب کن تا شهرهای همان استان را ببینی 👇"
)

PLACE_INVALID_TEXT = (
    "مقداری که ارسال کرده قابل قبول نیست ❌\n"
    f"بین {MIN_PLACE_LENGTH} تا {MAX_PLACE_LENGTH} حرف بنویس و با / شروع نکن."
)

CANCELLED_TEXT = "تغییر پروفایل لغو شد ✅"

# متن دکمه‌ها → (state، فیلد دیتابیس، برچسب، متن درخواست)
EDIT_OPTIONS: dict[str, tuple[str, str, str, str]] = {
    BTN_EDIT_NAME: (
        db.STATE_EDIT_NAME,
        "name",
        "نام",
        f"نام جدیدت را بنویس ✍️\nحداکثر {MAX_NAME_LENGTH} حرف، بدون /",
    ),
    BTN_EDIT_AGE: (
        db.STATE_EDIT_AGE,
        "age",
        "سن",
        f"سن جدیدت را بنویس 🎂\nیک عدد بین {MIN_AGE} تا {MAX_AGE}",
    ),
    BTN_EDIT_PROVINCE: (db.STATE_EDIT_PROVINCE, "province", "استان", PROVINCE_PROMPT),
    BTN_EDIT_CITY: (db.STATE_EDIT_CITY, "city", "شهر", CITY_PROMPT),
}

# همهٔ دکمه‌های منوها؛ اگر کاربر وسط تایپ یکی را بزند، تغییر لغو می‌شود.
MENU_BUTTONS = {
    BTN_CONNECT,
    BTN_SHARE,
    BTN_SETTINGS,
    BTN_HELP,
    BTN_SETTINGS_FOLLOWERS,
    BTN_SETTINGS_FOLLOWING,
    BTN_SETTINGS_LIKES,
    BTN_EDIT_BACK,
    *EDIT_OPTIONS,
}

STATE_TO_FIELD = {state: (field, label) for state, field, label, _ in EDIT_OPTIONS.values()}


def _validate_name(value: str) -> tuple[Any, str | None]:
    if not value or value.startswith("/") or len(value) > MAX_NAME_LENGTH:
        return None, NAME_INVALID_TEXT
    return value, None


def _validate_age(value: str) -> tuple[Any, str | None]:
    age = parse_age(value)
    return (age, None) if age is not None else (None, AGE_INVALID_TEXT)


def _validate_place(value: str) -> tuple[Any, str | None]:
    if not value or value.startswith("/") or not (MIN_PLACE_LENGTH <= len(value) <= MAX_PLACE_LENGTH):
        return None, PLACE_INVALID_TEXT
    return value, None


VALIDATORS: dict[str, Callable[[str], tuple[Any, str | None]]] = {
    "name": _validate_name,
    "age": _validate_age,
    "city": _validate_place,
}


class EditStateFilter(Filter):
    """فقط وقتی درست است که کاربر وسط تغییر یکی از فیلدهای پروفایل باشد."""

    async def __call__(self, message: Message) -> bool:
        if not message.from_user or not message.text:
            return False
        # /start باید همیشه اجرا شود؛ بقیهٔ متن‌های اسلش‌دار به‌عنوان مقدار نامعتبر بررسی می‌شوند.
        if message.text.split(maxsplit=1)[0].split("@")[0].lower() == "/start":
            return False
        user = await db.get_user(message.from_user.id)
        return bool(user) and user["state"] in STATE_TO_FIELD


@router.message(F.text.in_(EDIT_OPTIONS))
async def handle_edit_choice(message: Message) -> None:
    if not message.from_user or not message.text:
        return

    state, _, _, prompt = EDIT_OPTIONS[message.text]
    await db.get_or_create_user(message.from_user.id)
    await db.set_state(message.from_user.id, state)

    if state == db.STATE_EDIT_PROVINCE:
        await message.answer(prompt, reply_markup=provinces_keyboard())
        return

    if state == db.STATE_EDIT_CITY:
        user = await db.get_user(message.from_user.id)
        keyboard = cities_keyboard(user["province"]) if user and user["province"] else None
        if keyboard is None:
            await db.set_state(message.from_user.id, db.STATE_EDIT_PROVINCE)
            await message.answer(NO_PROVINCE_TEXT, reply_markup=provinces_keyboard())
            return
        await message.answer(prompt, reply_markup=keyboard)
        return

    await message.answer(prompt)


@router.message(EditStateFilter())
async def handle_edit_value(message: Message) -> None:
    if not message.from_user:
        return

    text = " ".join((message.text or "").split())

    if text == BTN_EDIT_BACK:
        await db.set_state(message.from_user.id, db.STATE_IDLE)
        await message.answer(EDIT_MENU_TEXT, reply_markup=edit_profile_keyboard())
        return

    # اگر کاربر یکی از دکمه‌های منو را زد، تغییر را لغو می‌کنیم.
    if text in MENU_BUTTONS:
        await db.set_state(message.from_user.id, db.STATE_IDLE)
        await message.answer(CANCELLED_TEXT, reply_markup=settings_menu_keyboard())
        return

    user = await db.get_user(message.from_user.id)
    if user is None:
        return

    # استان و شهر فقط با دکمه‌های شیشه‌ای انتخاب می‌شوند.
    if user["state"] == db.STATE_EDIT_PROVINCE:
        await message.answer(PROVINCE_TEXT_ONLY, reply_markup=provinces_keyboard())
        return

    if user["state"] == db.STATE_EDIT_CITY:
        keyboard = cities_keyboard(user["province"]) if user["province"] else None
        if keyboard is None:
            await db.set_state(message.from_user.id, db.STATE_EDIT_PROVINCE)
            await message.answer(NO_PROVINCE_TEXT, reply_markup=provinces_keyboard())
            return
        await message.answer(CITY_TEXT_ONLY, reply_markup=keyboard)
        return

    field, label = STATE_TO_FIELD[user["state"]]
    value, error = VALIDATORS[field](text)

    if error:
        await message.answer(error)
        return

    await db.update_user(message.from_user.id, **{field: value})
    await db.set_state(message.from_user.id, db.STATE_IDLE)
    logger.info("فیلد %s کاربر %s به %s تغییر کرد", field, message.from_user.id, value)
    await message.answer(
        f"✅ {label} تغییر کرد: <b>{value}</b>",
        reply_markup=edit_profile_keyboard(),
    )


@router.callback_query(F.data.startswith(CB_PROVINCE_PREFIX))
async def handle_province_choice(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return

    user = await db.get_user(callback.from_user.id)
    if user is None or user["state"] != db.STATE_EDIT_PROVINCE:
        await callback.answer(PROVINCE_STALE_CALLBACK, show_alert=True)
        return

    try:
        province = IRAN_PROVINCES[int(callback.data.removeprefix(CB_PROVINCE_PREFIX))]
    except (ValueError, IndexError):
        await callback.answer("این استان معتبر نیست.", show_alert=True)
        return

    await db.update_user(callback.from_user.id, province=province)
    logger.info("استان کاربر %s به %s تغییر کرد", callback.from_user.id, province)

    await callback.answer("ثبت شد ✅")
    if callback.message:
        await callback.message.edit_text(f"✅ استان تغییر کرد: <b>{province}</b>")
        await ask_city(callback.message, callback.from_user.id, province)


async def ask_city(message: Message, telegram_id: int, province: str) -> None:
    """بعد از انتخاب استان، شهرهای همان استان را نشان می‌دهد."""
    keyboard = cities_keyboard(province)
    if keyboard is None:
        await db.set_state(telegram_id, db.STATE_IDLE)
        await message.answer(
            "از منوی زیر ادامه بده 👇", reply_markup=edit_profile_keyboard()
        )
        return

    await db.set_state(telegram_id, db.STATE_EDIT_CITY)
    await message.answer(CITY_PROMPT, reply_markup=keyboard)


@router.callback_query(F.data.startswith(CB_CITY_PREFIX))
async def handle_city_choice(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return

    user = await db.get_user(callback.from_user.id)
    if user is None or user["state"] != db.STATE_EDIT_CITY:
        await callback.answer(CITY_STALE_CALLBACK, show_alert=True)
        return

    try:
        province_index, city_index = (
            int(part) for part in callback.data.removeprefix(CB_CITY_PREFIX).split(":")
        )
        province = IRAN_PROVINCES[province_index]
        city = IRAN_CITIES[province][city_index]
    except (ValueError, IndexError):
        await callback.answer("این شهر معتبر نیست.", show_alert=True)
        return

    if province != user["province"]:
        await callback.answer(CITY_STALE_CALLBACK, show_alert=True)
        return

    await db.update_user(callback.from_user.id, city=city)
    await db.set_state(callback.from_user.id, db.STATE_IDLE)
    logger.info("شهر کاربر %s به %s تغییر کرد", callback.from_user.id, city)

    await callback.answer("ثبت شد ✅")
    if callback.message:
        await callback.message.edit_text(f"✅ شهر تغییر کرد: <b>{city}</b>")
        await callback.message.answer(
            "از منوی زیر ادامه بده 👇", reply_markup=edit_profile_keyboard()
        )
