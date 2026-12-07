"""جست‌وجوی فیلتر شده: بازه سنی، استان، شهر، وضعیت چت و لیست کاربران.

همهٔ گزینه‌ها با دکمهٔ شیشه‌ای کار می‌کنند و فیلترهای انتخاب‌شده در ستون‌های
`filter_*` کاربر ذخیره می‌شوند تا صفحهٔ بعدی لیست و «لیست کشویی» (inline search)
همان فیلتر را به کار ببرند.
"""

from __future__ import annotations

import logging
from typing import Any

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Filter
from aiogram.types import (
    CallbackQuery,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    Message,
)

import db
import thumbnails
from config import Config
from handlers.menu import format_user_line
from handlers.onboarding import MAX_AGE, MIN_AGE, parse_age
from handlers.profile_edit import MENU_BUTTONS
from keyboards import (
    CB_FILTER_AGE,
    CB_FILTER_CITY,
    CB_FILTER_CITY_CLEAR,
    CB_FILTER_CITY_DONE,
    CB_FILTER_CITY_PREFIX,
    CB_FILTER_LIST,
    CB_FILTER_NEXT_PREFIX,
    CB_FILTER_PROVINCE,
    CB_FILTER_PROVINCE_CLEAR,
    CB_FILTER_PROVINCE_DONE,
    CB_FILTER_PROVINCE_PREFIX,
    CB_FILTER_STATUS,
    CB_FILTER_STATUS_PREFIX,
    CB_TARGET_FILTERED,
    IRAN_CITIES,
    IRAN_PROVINCES,
    filter_cities_keyboard,
    filter_list_keyboard,
    filter_menu_keyboard,
    filter_provinces_keyboard,
    filter_status_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="filtered")

PAGE_SIZE = 10
INLINE_LIMIT = 50

# استان‌ها و شهرهای انتخاب‌شده با ویرگول در یک ستون دیتابیس ذخیره می‌شوند.
FILTER_LIST_SEPARATOR = ","

FILTER_HEADER = "🔍 جست و جوی فیلتر شده"

AGE_MIN_PROMPT = (
    "🎂 بازه سنی\n\n"
    f"حداقل سن را به‌صورت یک عدد بین {MIN_AGE} تا {MAX_AGE} بفرست."
)

AGE_MAX_PROMPT = (
    "🎂 بازه سنی\n\n"
    "حالا حداکثر سن را بفرست؛ یک عدد بین {age_min} تا " + str(MAX_AGE) + "."
)

AGE_INVALID_TEXT = (
    f"عدد درستی نبود ❌ یک عدد بین {MIN_AGE} تا {MAX_AGE} بفرست."
)

AGE_ORDER_TEXT = "حداکثر سن باید بزرگ‌تر یا مساوی حداقل سن باشد. یک عدد درست بفرست."

PROVINCE_PROMPT = (
    "🗺 استان‌های مورد نظرت را از دکمه‌های زیر انتخاب کن 👇\n\n"
    "هر دکمه‌ای را بزنی یک ✅ جلوش می‌آید و می‌توانی چند استان را با هم انتخاب کنی.\n"
    "وقتی انتخاب‌هایت تمام شد، «✅ تایید» را بزن تا فیلتر ثبت شود.\n"
    "با «🌐 همهٔ استان‌ها» فیلتر استان کامل برداشته می‌شود."
)

CITY_PROMPT = (
    "🏙 شهرهای مورد نظرت را از دکمه‌های زیر انتخاب کن 👇\n\n"
    "هر دکمه‌ای را بزنی یک ✅ جلوش می‌آید و می‌توانی چند شهر را با هم انتخاب کنی.\n"
    "وقتی انتخاب‌هایت تمام شد، «✅ تایید» را بزن تا فیلتر ثبت شود.\n"
    "با «🌐 همهٔ شهرها» فیلتر شهر برداشته می‌شود."
)

CITY_NEEDS_PROVINCE_TEXT = "اول استان را انتخاب کن، بعد شهر را."

STATUS_PROMPT = (
    "💬 وضعیت چت\n\n"
    "کدام کاربران را نشان بدهم؟\n"
    "«بدون چت» یعنی کسانی که الان آزادند."
)

NO_USER_TEXT = "کاربری با این فیلتر پیدا نشد."

CHAT_STATUS_LABELS = {
    db.FILTER_CHAT_ANY: "🌐 همهٔ آنلاین‌ها",
    db.FILTER_CHAT_FREE: "🟢 آنلاین‌های بدون چت",
}

# وضعیت آنلاین بودن کاربر در نتایج لیست کشویی.
USER_STATE_LABELS = {
    db.STATE_IDLE: "🟢 آنلاین",
    db.STATE_SEARCHING: "🟢 آنلاین",
    db.STATE_CHATTING: "🟢 آنلاین",
    db.STATE_CHAT_DM: "🟢 آنلاین",
}

GENDER_EMOJIS = {"male": "👦", "female": "👧"}


def filter_list(value: Any) -> list[str]:
    """فیلتر ذخیره‌شده (جداشده با ویرگول) را به فهرست تبدیل می‌کند.

    دیتابیس‌های قدیمی یک مقدار تک‌تایی در همین ستون‌ها دارند و همان هم درست
    خوانده می‌شود.
    """
    if not value:
        return []
    return [item.strip() for item in str(value).split(FILTER_LIST_SEPARATOR) if item.strip()]


def filter_value(items: list[str]) -> str | None:
    """فهرست انتخاب‌ها را برای ذخیره در دیتابیس به متن تبدیل می‌کند."""
    return FILTER_LIST_SEPARATOR.join(items) if items else None


def city_provinces(provinces: list[str], cities: list[str]) -> list[str]:
    """فقط شهرهایی که هنوز زیر یکی از استان‌های انتخاب‌شده هستند."""
    allowed = {
        city for province in provinces for city in IRAN_CITIES.get(province, [])
    }
    return [city for city in cities if city in allowed]


def filters_of(user: dict[str, Any] | None) -> dict[str, Any]:
    """فیلتر ذخیره‌شدهٔ کاربر."""
    user = user or {}
    return {
        "age_min": user.get("filter_age_min"),
        "age_max": user.get("filter_age_max"),
        "provinces": filter_list(user.get("filter_province")),
        "cities": filter_list(user.get("filter_city")),
        "chat_status": user.get("filter_chat_status") or db.FILTER_CHAT_ANY,
    }


def filter_summary(filters: dict[str, Any]) -> str:
    parts = []
    age_min, age_max = filters["age_min"], filters["age_max"]
    if age_min is not None and age_max is not None:
        parts.append(f"🎂 {age_min} تا {age_max} سال")
    elif age_min is not None:
        parts.append(f"🎂 بالای {age_min} سال")
    elif age_max is not None:
        parts.append(f"🎂 زیر {age_max} سال")

    if filters["provinces"]:
        parts.append(f"🗺 {'، '.join(filters['provinces'])}")
    if filters["cities"]:
        parts.append(f"🏙 {'، '.join(filters['cities'])}")

    status = filters["chat_status"]
    if status in CHAT_STATUS_LABELS:
        parts.append(CHAT_STATUS_LABELS[status])

    return " | ".join(parts) if parts else "بدون فیلتر"


def menu_text(filters: dict[str, Any]) -> str:
    return (
        f"{FILTER_HEADER}\n\n"
        f"فیلتر فعلی: {filter_summary(filters)}\n\n"
        "یکی از گزینه‌های زیر را انتخاب کن:"
    )


async def _show_menu(callback: CallbackQuery) -> None:
    user = await db.get_user(callback.from_user.id) if callback.from_user else None
    if callback.message:
        try:
            await callback.message.edit_text(
                menu_text(filters_of(user)), reply_markup=filter_menu_keyboard()
            )
        except TelegramBadRequest:
            await callback.message.answer(
                menu_text(filters_of(user)), reply_markup=filter_menu_keyboard()
            )


def list_text(filters: dict[str, Any], rows: list[dict[str, Any]], offset: int, total: int) -> str:
    header = (
        f"👥 کاربران ({total} نفر)\n"
        f"فیلتر: {filter_summary(filters)}\n"
    )
    if not rows:
        return header + "\n" + NO_USER_TEXT

    lines = [
        format_user_line(offset + index, int(row["telegram_id"]), row)
        for index, row in enumerate(rows, 1)
    ]
    return header + "\n" + "\n".join(lines)


async def _load_page(
    viewer_id: int, filters: dict[str, Any], offset: int
) -> tuple[list[dict[str, Any]], int]:
    return await db.search_profiles(
        viewer_id,
        age_min=filters["age_min"],
        age_max=filters["age_max"],
        provinces=filters["provinces"] or None,
        cities=filters["cities"] or None,
        chat_status=filters["chat_status"],
        limit=PAGE_SIZE,
        offset=offset,
    )


@router.callback_query(F.data == CB_TARGET_FILTERED)
async def handle_filtered_menu(callback: CallbackQuery) -> None:
    if not callback.from_user:
        await callback.answer()
        return
    await db.get_or_create_user(callback.from_user.id)
    await callback.answer()
    await _show_menu(callback)


@router.callback_query(F.data == CB_FILTER_AGE)
async def handle_filter_age(callback: CallbackQuery) -> None:
    if not callback.from_user:
        await callback.answer()
        return

    await db.set_state(callback.from_user.id, db.STATE_FILTER_AGE_MIN)
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(AGE_MIN_PROMPT)


@router.callback_query(F.data == CB_FILTER_PROVINCE)
async def handle_filter_province(callback: CallbackQuery) -> None:
    if not callback.from_user:
        await callback.answer()
        return

    await callback.answer()
    user = await db.get_user(callback.from_user.id)
    if callback.message:
        try:
            await callback.message.edit_text(
                PROVINCE_PROMPT,
                reply_markup=filter_provinces_keyboard(filters_of(user)["provinces"]),
            )
        except TelegramBadRequest:
            logger.debug("نمایش دکمه‌های استان ممکن نشد")


@router.callback_query(F.data == CB_FILTER_PROVINCE_CLEAR)
async def handle_filter_province_clear(callback: CallbackQuery) -> None:
    """برداشتن فیلتر استان تا همهٔ استان‌ها در نتایج بیان."""
    if not callback.from_user:
        await callback.answer()
        return

    # شهر بدون استان معنی ندارد، پس فیلتر شهر هم برداشته می‌شود.
    await db.update_user(
        callback.from_user.id, filter_province=None, filter_city=None
    )
    await callback.answer("🌐 همهٔ استان‌ها")
    await _show_menu(callback)


@router.callback_query(F.data == CB_FILTER_PROVINCE_DONE)
async def handle_filter_province_done(callback: CallbackQuery) -> None:
    await callback.answer("✅ فیلتر استان ثبت شد")
    await _show_menu(callback)


@router.callback_query(F.data.startswith(CB_FILTER_PROVINCE_PREFIX))
async def handle_filter_province_choice(callback: CallbackQuery) -> None:
    """هر دکمهٔ استان انتخابش را برمی‌گرداند (✅) یا برمی‌دارد."""
    if not callback.from_user or not callback.data:
        await callback.answer()
        return

    raw = callback.data.removeprefix(CB_FILTER_PROVINCE_PREFIX)
    if not raw.isdigit() or int(raw) >= len(IRAN_PROVINCES):
        await callback.answer("این دکمه معتبر نیست.", show_alert=True)
        return

    province = IRAN_PROVINCES[int(raw)]
    user = await db.get_user(callback.from_user.id)
    filters = filters_of(user)
    provinces = list(filters["provinces"])
    if province in provinces:
        provinces.remove(province)
        note = f"برداشته شد: {province}"
    else:
        provinces.append(province)
        note = f"انتخاب شد: {province}"

    # شهرهایی که دیگر زیر استان‌های انتخاب‌شده نیستند پاک می‌شوند.
    cities = city_provinces(provinces, filters["cities"])
    await db.update_user(
        callback.from_user.id,
        filter_province=filter_value(provinces),
        filter_city=filter_value(cities),
    )
    await callback.answer(note)
    if callback.message:
        try:
            await callback.message.edit_reply_markup(
                reply_markup=filter_provinces_keyboard(provinces)
            )
        except TelegramBadRequest:
            logger.debug("به‌روزرسانی تیک استان‌ها ممکن نشد")


@router.callback_query(F.data == CB_FILTER_CITY)
async def handle_filter_city(callback: CallbackQuery) -> None:
    if not callback.from_user:
        await callback.answer()
        return

    user = await db.get_user(callback.from_user.id)
    filters = filters_of(user)
    if not filters["provinces"]:
        await callback.answer(CITY_NEEDS_PROVINCE_TEXT, show_alert=True)
        return

    keyboard = filter_cities_keyboard(filters["provinces"], filters["cities"])
    if keyboard is None:
        await callback.answer("برای این استان شهری ثبت نشده است.", show_alert=True)
        return

    await callback.answer()
    if callback.message:
        try:
            await callback.message.edit_text(
                f"{CITY_PROMPT}\n\n🗺 {'، '.join(filters['provinces'])}",
                reply_markup=keyboard,
            )
        except TelegramBadRequest:
            logger.debug("نمایش دکمه‌های شهر ممکن نشد")


@router.callback_query(F.data == CB_FILTER_CITY_CLEAR)
async def handle_filter_city_clear(callback: CallbackQuery) -> None:
    """برداشتن فیلتر شهر تا همهٔ شهرهای استان انتخاب‌شده بیان."""
    if not callback.from_user:
        await callback.answer()
        return

    await db.update_user(callback.from_user.id, filter_city=None)
    await callback.answer("🌐 همهٔ شهرها")
    await _show_menu(callback)


@router.callback_query(F.data == CB_FILTER_CITY_DONE)
async def handle_filter_city_done(callback: CallbackQuery) -> None:
    await callback.answer("✅ فیلتر شهر ثبت شد")
    await _show_menu(callback)


@router.callback_query(F.data.startswith(CB_FILTER_CITY_PREFIX))
async def handle_filter_city_choice(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return

    raw = callback.data.removeprefix(CB_FILTER_CITY_PREFIX).split(":")
    if len(raw) != 2 or not all(part.isdigit() for part in raw):
        await callback.answer("این دکمه معتبر نیست.", show_alert=True)
        return

    province_index, city_index = int(raw[0]), int(raw[1])
    if province_index >= len(IRAN_PROVINCES):
        await callback.answer("این دکمه معتبر نیست.", show_alert=True)
        return

    province = IRAN_PROVINCES[province_index]
    cities = IRAN_CITIES.get(province, [])
    if city_index >= len(cities):
        await callback.answer("این دکمه معتبر نیست.", show_alert=True)
        return

    city = cities[city_index]
    user = await db.get_user(callback.from_user.id)
    filters = filters_of(user)
    selected = list(filters["cities"])
    if city in selected:
        selected.remove(city)
        note = f"برداشته شد: {city}"
    else:
        selected.append(city)
        note = f"انتخاب شد: {city}"

    await db.update_user(
        callback.from_user.id, filter_city=filter_value(selected)
    )
    await callback.answer(note)
    if callback.message:
        keyboard = filter_cities_keyboard(filters["provinces"], selected)
        if keyboard is not None:
            try:
                await callback.message.edit_reply_markup(reply_markup=keyboard)
            except TelegramBadRequest:
                logger.debug("به‌روزرسانی تیک شهرها ممکن نشد")


@router.callback_query(F.data == CB_FILTER_STATUS)
async def handle_filter_status(callback: CallbackQuery) -> None:
    await callback.answer()
    if callback.message:
        await callback.message.edit_text(
            STATUS_PROMPT, reply_markup=filter_status_keyboard()
        )


@router.callback_query(F.data.startswith(CB_FILTER_STATUS_PREFIX))
async def handle_filter_status_choice(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return

    value = callback.data.removeprefix(CB_FILTER_STATUS_PREFIX)
    if value not in (db.FILTER_CHAT_ANY, db.FILTER_CHAT_FREE):
        await callback.answer("این دکمه معتبر نیست.", show_alert=True)
        return

    await db.update_user(callback.from_user.id, filter_chat_status=value)
    await callback.answer(CHAT_STATUS_LABELS[value])
    await _show_menu(callback)


@router.callback_query(F.data == CB_FILTER_LIST)
async def handle_filter_list(callback: CallbackQuery) -> None:
    if not callback.from_user:
        await callback.answer()
        return

    user = await db.get_user(callback.from_user.id)
    filters = filters_of(user)
    rows, total = await _load_page(callback.from_user.id, filters, 0)

    await callback.answer()
    if callback.message:
        await callback.message.answer(
            list_text(filters, rows, 0, total),
            reply_markup=filter_list_keyboard(PAGE_SIZE, total > len(rows)),
        )


@router.callback_query(F.data.startswith(CB_FILTER_NEXT_PREFIX))
async def handle_filter_next(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return

    raw = callback.data.removeprefix(CB_FILTER_NEXT_PREFIX)
    if not raw.isdigit():
        await callback.answer("این دکمه معتبر نیست.", show_alert=True)
        return

    offset = int(raw)
    user = await db.get_user(callback.from_user.id)
    filters = filters_of(user)
    rows, total = await _load_page(callback.from_user.id, filters, offset)

    if not rows:
        await callback.answer("نفر دیگری با این فیلتر نیست.", show_alert=True)
        return

    await callback.answer()
    if callback.message:
        try:
            await callback.message.edit_text(
                list_text(filters, rows, offset, total),
                reply_markup=filter_list_keyboard(
                    offset + PAGE_SIZE, offset + len(rows) < total
                ),
            )
        except TelegramBadRequest:
            logger.debug("تغییر صفحهٔ لیست کاربران ممکن نشد")


def chat_label(row: dict[str, Any]) -> str:
    """وضعیت چت کاربر: آزاد، مشغول چت یا در حال جست‌وجو."""
    state = str(row.get("state") or "")
    if state in (db.STATE_CHATTING, db.STATE_CHAT_DM):
        return "💬 مشغول چت"
    if state == db.STATE_SEARCHING:
        return "🔎 در حال جست و جو"
    return "💬 آمادهٔ چت"


def inline_card(row: dict[str, Any], has_photo: bool = False) -> tuple[str, str]:
    """عنوان و متن جزئیات یک نتیجه در لیست کشویی.

    عنوان: ایموجی جنسیت، نام و شناسهٔ ربات. وقتی عکس پروفایل کنار نتیجه
    نمایش داده می‌شود، ایموجی جنسیت لازم نیست.
    جزئیات: سن، استان/شهر، آنلاین بودن و وضعیت چت.
    """
    name = row["name"] or f"کاربر {row['telegram_id']}"
    gender_emoji = "" if has_photo else GENDER_EMOJIS.get(str(row["gender"]), "")
    title = f"{gender_emoji} {name} — 🆔 /{row['user_id']}".strip()

    facts = []
    if row["age"]:
        facts.append(f"🎂 {row['age']} سال")
    location = "، ".join(
        str(part) for part in (row["province"], row["city"]) if part
    )
    if location:
        facts.append(f"📍 {location}")

    state_line = " · ".join(
        (
            USER_STATE_LABELS.get(str(row["state"]), "🟢 آنلاین"),
            chat_label(row),
        )
    )

    lines = [" · ".join(facts) or "بدون اطلاعات بیشتر", state_line]
    return title, "\n".join(lines)


def inline_result(
    row: dict[str, Any], thumbnail_url: str | None = None
) -> InlineQueryResultArticle:
    """یک نتیجهٔ لیست کشویی: عکس پروفایل، نام، سن، شهر، وضعیت و شناسه.

    نوع نتیجه «article» است چون تلگرام نتیجه‌های عکسی را همیشه به‌صورت گالری
    عکس بزرگ نشان می‌دهد و title/description/caption آن‌ها را نمی‌نویسد.
    عکس در article فقط با ``thumbnail_url`` (آدرس عمومی) نمایش داده می‌شود.
    """
    name, details = inline_card(row, has_photo=bool(thumbnail_url))
    # با انتخاب هر نفر فقط شناسهٔ رباتش به‌صورت /Ab3dE9xY فرستاده
    # می‌شود؛ همان پیامی که هندلر پروفایل را بالا می‌آورد.
    return InlineQueryResultArticle(
        id=str(row["telegram_id"]),
        title=name,
        description=details,
        thumbnail_url=thumbnail_url,
        input_message_content=InputTextMessageContent(
            message_text=f"/{row['user_id']}"
        ),
    )


class FilterAgeInput(Filter):
    """فقط وقتی درست است که کاربر وسط وارد کردن بازهٔ سنی باشد."""

    async def __call__(self, message: Message) -> bool:
        if not message.from_user or not message.text:
            return False
        user = await db.get_user(message.from_user.id)
        return bool(user) and user["state"] in (
            db.STATE_FILTER_AGE_MIN,
            db.STATE_FILTER_AGE_MAX,
        )


@router.message(FilterAgeInput())
async def handle_filter_age_input(message: Message) -> None:
    if not message.from_user:
        return

    user = await db.get_user(message.from_user.id)
    if user is None:
        return

    text = (message.text or "").strip()
    if text in MENU_BUTTONS:
        # دکمهٔ منو، بازهٔ سنی را نیمه‌کاره رها می‌کند.
        await db.set_state(message.from_user.id, db.STATE_IDLE)
        return

    age = parse_age(text)
    if age is None:
        await message.answer(AGE_INVALID_TEXT)
        return

    if user["state"] == db.STATE_FILTER_AGE_MIN:
        await db.update_user(
            message.from_user.id, filter_age_min=age, state=db.STATE_FILTER_AGE_MAX
        )
        await message.answer(AGE_MAX_PROMPT.format(age_min=age))
        return

    age_min = user["filter_age_min"]
    if age_min is not None and age < int(age_min):
        await message.answer(AGE_ORDER_TEXT)
        return

    await db.update_user(
        message.from_user.id,
        filter_age_max=age,
        state=db.STATE_IDLE,
    )
    updated = await db.get_user(message.from_user.id)
    await message.answer(
        menu_text(filters_of(updated)), reply_markup=filter_menu_keyboard()
    )


def _inline_results(
    rows: list[dict[str, Any]], thumbs: dict[str, str]
) -> list[InlineQueryResultArticle]:
    return [
        inline_result(row, thumbs.get(str(row.get("profile_photo_id") or "")))
        for row in rows
    ]


async def _answer(
    inline: InlineQuery,
    results: list[InlineQueryResultArticle],
    rows: list[dict[str, Any]] | None = None,
) -> bool:
    """پاسخ inline؛ اگر تلگرام پاسخ را رد کرد، دوباره بدون عکس فرستاده می‌شود.

    بدون این بازگشت، یک آدرس عکس مشکل‌دار باعث می‌شد کل لیست کشویی بالا نیاید.
    """
    try:
        await inline.answer(results, cache_time=0, is_personal=True)
        return True
    except TelegramBadRequest:
        logger.warning("پاسخ لیست کشویی با عکس رد شد؛ بدون عکس تلاش می‌شود")
    except Exception:
        logger.exception("پاسخ لیست کشویی ناموفق بود؛ بدون عکس تلاش می‌شود")

    if not rows:
        return False
    try:
        await inline.answer(_inline_results(rows, {}), cache_time=0, is_personal=True)
        return True
    except Exception:
        logger.exception("پاسخ لیست کشویی بدون عکس هم ناموفق بود")
        return False


async def _serve_inline(bot: Bot, inline: InlineQuery, config: Config) -> None:
    """لیست کشویی را با عکس‌های کش‌شده می‌فرستد؛ هیچ دانلودی معطلش نمی‌کند."""
    user = await db.get_user(inline.from_user.id)
    filters = filters_of(user)
    rows, _ = await db.search_profiles(
        inline.from_user.id,
        age_min=filters["age_min"],
        age_max=filters["age_max"],
        provinces=filters["provinces"] or None,
        cities=filters["cities"] or None,
        chat_status=filters["chat_status"],
        limit=INLINE_LIMIT,
        offset=0,
    )

    logger.info("inline_query از %s: %s نتیجه", inline.from_user.id, len(rows))

    if not rows:
        await _answer(
            inline,
            [
                InlineQueryResultArticle(
                    id="empty",
                    title="کاربری با این فیلتر پیدا نشد",
                    description="فیلتر را از منوی «جست و جوی فیلتر شده» عوض کن.",
                    input_message_content=InputTextMessageContent(
                        message_text=NO_USER_TEXT
                    ),
                )
            ],
        )
        return

    # فقط عکس‌هایی که از قبل آپلود و کش شده‌اند کنار نتیجه می‌آیند؛ بقیه در
    # پس‌زمینه و چندتایی آماده می‌شوند تا پاسخ inline هیچ‌وقت کند نشود.
    try:
        thumbs = await thumbnails.cached_for(config, rows)
    except Exception:
        logger.debug("خواندن عکس‌های کش‌شده ناموفق بود", exc_info=True)
        thumbs = {}

    await _answer(inline, _inline_results(rows, thumbs), rows)

    missing = [
        str(row["profile_photo_id"])
        for row in rows
        if row.get("profile_photo_id")
        and str(row["profile_photo_id"]) not in thumbs
    ]
    thumbnails.prefetch(bot, config, missing)


@router.inline_query()
async def handle_inline_search(
    inline: InlineQuery, bot: Bot, config: Config
) -> None:
    """لیست کشویی: همهٔ کاربران مطابق فیلتر ذخیره‌شدهٔ خود کاربر.

    متن کوئری مهم نیست؛ هر چه تایپ شده باشد همان لیست فیلترشده برمی‌گردد.
    هر خطا هم به یک پاسخ کوتاه تبدیل می‌شود تا لیست هیچ‌وقت بی‌جواب نماند.

    ترتیب آرگومان‌ها مهم است: aiogram خود رویداد را به‌صورت آرگومان اول
    (اعم از ``inline`` اینجا یا ``message``/``callback`` در بقیهٔ هندلرها)
    پاس می‌دهد؛ اگر ``bot`` اول بیاید، فراخوانی با
    «got multiple values for argument 'bot'» می‌شکند و تلگرام هیچ پاسخی
    نمی‌گیرد و فقط اسپینر می‌چرخد.
    """
    logger.info(
        "inline_query دریافت شد از %s (query=%r)", inline.from_user.id, inline.query
    )

    try:
        await _serve_inline(bot, inline, config)
    except Exception:
        logger.exception("پاسخ دادن به inline_query ناموفق بود")
        try:
            await inline.answer(
                [
                    InlineQueryResultArticle(
                        id="failed",
                        title="لیست باز نشد؛ یک بار دیگر امتحان کن",
                        description="اگر باز هم نیامد، فیلتر را از منوی ربات عوض کن.",
                        input_message_content=InputTextMessageContent(
                            message_text=NO_USER_TEXT
                        ),
                    )
                ],
                cache_time=0,
                is_personal=True,
            )
        except Exception:
            logger.debug("پاسخ اضطراری inline هم نرفت", exc_info=True)
