"""بخش مخفی ادمین.

فقط کسانی که شناسهٔ تلگرامشان در `ADMIN_IDS` فایل `.env` باشد با فرستادن
`/admin` وارد این بخش می‌شوند. برای هر کاربر دیگری ربات هیچ پاسخی نمی‌دهد تا
وجود این بخش لو نرود؛ به همین دلیل `/admin` از بررسی ثبت‌نام هم معاف است.

پنل ادمین این کارها را دارد: بن کردن (با مدت دلخواه)، رفع بن، کم/زیاد کردن
سکه، تغییر اشتراک، دیدن اطلاعات یک کاربر و آمار کلی ربات.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command, Filter
from aiogram.types import CallbackQuery, Message, TelegramObject

import db
from config import Config
from handlers.menu import SUBSCRIPTION_LABELS, profile_text
from handlers.onboarding import PERSIAN_DIGITS
from keyboards import (
    BAN_DURATIONS,
    BTN_ADMIN_BACK,
    BTN_ADMIN_BAN,
    BTN_ADMIN_COINS,
    BTN_ADMIN_INFO,
    BTN_ADMIN_STATS,
    BTN_ADMIN_SUB,
    BTN_ADMIN_UNBAN,
    CB_ADMIN_BAN_PREFIX,
    admin_ban_duration_keyboard,
    admin_keyboard,
    main_menu_keyboard,
)

logger = logging.getLogger(__name__)

router = Router(name="admin")

ADMIN_PANEL_TEXT = (
    "🛠 پنل ادمین\n\n"
    "یکی از گزینه‌های زیر را انتخاب کن:\n"
    "• 🚫 بن کردن کاربر (با مدت دلخواه)\n"
    "• ✅ رفع بن کاربر\n"
    "• 🪙 مدیریت سکه\n"
    "• 💎 تغییر اشتراک\n"
    "• 👤 اطلاعات کاربر\n"
    "• 📊 آمار ربات"
)

ADMIN_BACK_TEXT = "از پنل ادمین خارج شدی."

BAN_TARGET_PROMPT = (
    "🚫 بن کردن کاربر\n\n"
    "شناسهٔ عددی تلگرام یا شناسهٔ هشت‌حرفی ربات را بفرست.\n"
    "برای لغو «🔙 خروج از پنل ادمین» را بزن."
)

UNBAN_PROMPT = (
    "✅ رفع بن کاربر\n\n"
    "شناسهٔ عددی تلگرام یا شناسهٔ هشت‌حرفی ربات را بفرست."
)

COINS_PROMPT = (
    "🪙 مدیریت سکه\n\n"
    "شناسه و مقدار را با فاصله بفرست، مثلاً:\n"
    "`123456789 +50` (افزایش) یا `123456789 -20` (کاهش)"
)

SUB_PROMPT = (
    "💎 تغییر اشتراک\n\n"
    "شناسه و نوع اشتراک را با فاصله بفرست، مثلاً:\n"
    "`123456789 vip`\n"
    "نوع‌ها: free، vip، ultimate"
)

INFO_PROMPT = (
    "👤 اطلاعات کاربر\n\n"
    "شناسهٔ عددی تلگرام یا شناسهٔ هشت‌حرفی ربات را بفرست."
)

USER_NOT_FOUND_TEXT = "کاربری با این شناسه پیدا نشد."

BAD_ADMIN_TARGET_TEXT = "روی این کاربر نمی‌توانی این کار را انجام بدهی."

BAD_FORMAT_TEXT = "فرمت درست نیست. دوباره با همان قالب بفرست."


def human_duration(seconds: int) -> str:
    """مدت باقی‌ماندهٔ بن را خوانا می‌کند."""
    if seconds <= 60:
        return "کمتر از یک دقیقه"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} دقیقه"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} ساعت"
    return f"{hours // 24} روز"


def ban_notice(status: dict[str, Any]) -> str:
    if status.get("banned_until") is None:
        return "🚫 دسترسی شما به ربات برای همیشه مسدود شده است."
    seconds = int(status.get("seconds_left") or 0)
    return f"🚫 دسترسی شما به ربات تا {human_duration(seconds)} دیگر مسدود است."


class BanMiddleware(BaseMiddleware):
    """کاربر بن‌شده هیچ کاری در ربات نمی‌تواند بکند."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user is None or user.is_bot:
            return await handler(event, data)

        config: Config | None = data.get("config")
        if config is not None and config.is_admin(user.id):
            return await handler(event, data)

        try:
            status = await db.ban_status(user.id)
        except Exception:  # خطای دیتابیس نباید ربات را از کار بیندازد
            logger.exception("بررسی بن کاربر %s ناموفق بود", user.id)
            return await handler(event, data)

        if status is None:
            return await handler(event, data)

        await event.answer(ban_notice(status))
        return None


def _is_admin(message: Message | CallbackQuery, config: Config) -> bool:
    return bool(message.from_user) and config.is_admin(message.from_user.id)


@router.message(Command("admin"))
async def handle_admin(message: Message, config: Config) -> None:
    if message.from_user is None:
        return

    if not config.is_admin(message.from_user.id):
        # بی‌صدا رد می‌شود تا هیچ نشانه‌ای از وجود این بخش نماند.
        logger.debug("درخواست /admin از کاربر غیرادمین %s نادیده گرفته شد", message.from_user.id)
        return

    logger.info("ادمین %s وارد پنل شد", message.from_user.id)
    await db.get_or_create_user(message.from_user.id)
    await db.set_state(message.from_user.id, db.STATE_ADMIN)
    await message.answer(ADMIN_PANEL_TEXT, reply_markup=admin_keyboard())


@router.message(F.text == BTN_ADMIN_BACK)
async def handle_admin_back(message: Message) -> None:
    if message.from_user is None:
        return

    await db.set_state(message.from_user.id, db.STATE_IDLE)
    await message.answer(ADMIN_BACK_TEXT, reply_markup=main_menu_keyboard())


@router.message(F.text == BTN_ADMIN_STATS)
async def handle_admin_stats(message: Message, config: Config) -> None:
    if not _is_admin(message, config):
        return

    stats = await db.admin_stats()
    await message.answer(
        "📊 آمار ربات\n\n"
        f"👥 کل کاربران: {stats.get('total', 0)}\n"
        f"✅ ثبت‌نام‌کرده: {stats.get('registered', 0)}\n"
        f"💬 در حال چت: {stats.get('chatting', 0)}\n"
        f"🔎 در صف جست و جو: {stats.get('searching', 0)}\n"
        f"🚫 بن‌شده: {stats.get('banned', 0)}\n\n"
        f"💎 VIP: {stats.get('vip', 0)} | Ultimate: {stats.get('ultimate', 0)}",
        reply_markup=admin_keyboard(),
    )


@router.message(F.text == BTN_ADMIN_BAN)
async def handle_admin_ban_start(message: Message, config: Config) -> None:
    if not _is_admin(message, config) or message.from_user is None:
        return

    await db.set_state(message.from_user.id, db.STATE_ADMIN_BAN)
    await message.answer(BAN_TARGET_PROMPT, reply_markup=admin_keyboard())


@router.message(F.text == BTN_ADMIN_UNBAN)
async def handle_admin_unban_start(message: Message, config: Config) -> None:
    if not _is_admin(message, config) or message.from_user is None:
        return

    await db.set_state(message.from_user.id, db.STATE_ADMIN_UNBAN)
    await message.answer(UNBAN_PROMPT, reply_markup=admin_keyboard())


@router.message(F.text == BTN_ADMIN_COINS)
async def handle_admin_coins_start(message: Message, config: Config) -> None:
    if not _is_admin(message, config) or message.from_user is None:
        return

    await db.set_state(message.from_user.id, db.STATE_ADMIN_COINS)
    await message.answer(COINS_PROMPT, reply_markup=admin_keyboard())


@router.message(F.text == BTN_ADMIN_SUB)
async def handle_admin_sub_start(message: Message, config: Config) -> None:
    if not _is_admin(message, config) or message.from_user is None:
        return

    await db.set_state(message.from_user.id, db.STATE_ADMIN_SUB)
    await message.answer(SUB_PROMPT, reply_markup=admin_keyboard())


@router.message(F.text == BTN_ADMIN_INFO)
async def handle_admin_info_start(message: Message, config: Config) -> None:
    if not _is_admin(message, config) or message.from_user is None:
        return

    await db.set_state(message.from_user.id, db.STATE_ADMIN_INFO)
    await message.answer(INFO_PROMPT, reply_markup=admin_keyboard())


class AdminInputFilter(Filter):
    """فقط وقتی درست است که ادمین وسط وارد کردن مقدار یک دستور باشد."""

    async def __call__(self, message: Message) -> bool:
        if not message.from_user or not message.text:
            return False
        user = await db.get_user(message.from_user.id)
        return bool(user) and user["state"] in (
            db.STATE_ADMIN_BAN,
            db.STATE_ADMIN_UNBAN,
            db.STATE_ADMIN_COINS,
            db.STATE_ADMIN_SUB,
            db.STATE_ADMIN_INFO,
        )


async def _short_user_card(user: dict[str, Any]) -> str:
    profile = await db.get_profile(int(user["telegram_id"])) or user
    name = profile.get("name") or "بدون نام"
    status = await db.ban_status(int(user["telegram_id"]))
    ban_line = "🚫 بن‌شده" if status else "✅ آزاد"
    return (
        f"👤 {name}\n"
        f"🆔 تلگرام: {user['telegram_id']}\n"
        f"🏷 شناسهٔ ربات: /{profile.get('user_id')}\n"
        f"وضعیت: {ban_line}"
    )


@router.message(AdminInputFilter())
async def handle_admin_input(message: Message, config: Config) -> None:
    if not _is_admin(message, config) or message.from_user is None:
        return

    admin = await db.get_user(message.from_user.id)
    if admin is None:
        return

    text = (message.text or "").strip()
    state = admin["state"]

    if state == db.STATE_ADMIN_BAN:
        target = await db.find_user(text)
        if target is None:
            await message.answer(USER_NOT_FOUND_TEXT)
            return
        if target["telegram_id"] == admin["telegram_id"] or config.is_admin(
            int(target["telegram_id"])
        ):
            await message.answer(BAD_ADMIN_TARGET_TEXT)
            return

        await db.set_state(message.from_user.id, db.STATE_ADMIN)
        await message.answer(
            f"{await _short_user_card(target)}\n\nمدت بن را انتخاب کن:",
            reply_markup=admin_ban_duration_keyboard(int(target["telegram_id"])),
        )
        return

    if state == db.STATE_ADMIN_UNBAN:
        target = await db.find_user(text)
        if target is None:
            await message.answer(USER_NOT_FOUND_TEXT)
            return
        removed = await db.unban_user(int(target["telegram_id"]))
        await message.answer(
            "✅ بن این کاربر برداشته شد." if removed else "این کاربر از قبل بن نبود.",
            reply_markup=admin_keyboard(),
        )
        return

    if state == db.STATE_ADMIN_COINS:
        parts = text.translate(PERSIAN_DIGITS).split()
        if len(parts) != 2:
            await message.answer(BAD_FORMAT_TEXT)
            return

        identifier, amount_raw = parts
        sign = -1 if amount_raw.startswith("-") else 1
        digits = amount_raw.lstrip("+/-")
        if not digits.isdigit():
            await message.answer(BAD_FORMAT_TEXT)
            return

        target = await db.find_user(identifier)
        if target is None:
            await message.answer(USER_NOT_FOUND_TEXT)
            return

        updated = await db.add_coins(int(target["telegram_id"]), sign * int(digits))
        if updated is None:
            await message.answer(USER_NOT_FOUND_TEXT)
            return

        await message.answer(
            f"🪙 سکهٔ کاربر {target['name'] or target['telegram_id']} شد: {updated['coins']}",
            reply_markup=admin_keyboard(),
        )
        return

    if state == db.STATE_ADMIN_SUB:
        parts = text.split()
        if len(parts) != 2:
            await message.answer(BAD_FORMAT_TEXT)
            return

        identifier, status = parts[0], parts[1].lower()
        if status == "premium":
            status = db.SUBSCRIPTION_VIP
        if status not in db.SUBSCRIPTIONS:
            await message.answer(
                "نوع اشتراک نامعتبر است. یکی از free، vip یا ultimate را بفرست."
            )
            return

        target = await db.find_user(identifier)
        if target is None:
            await message.answer(USER_NOT_FOUND_TEXT)
            return

        await db.set_subscription_status(int(target["telegram_id"]), status)
        await message.answer(
            f"💎 اشتراک {target['name'] or target['telegram_id']} شد: "
            f"{SUBSCRIPTION_LABELS[status]}",
            reply_markup=admin_keyboard(),
        )
        return

    if state == db.STATE_ADMIN_INFO:
        target = await db.find_user(text)
        if target is None:
            await message.answer(USER_NOT_FOUND_TEXT)
            return

        profile = await db.get_profile(int(target["telegram_id"])) or target
        ban = await db.ban_status(int(target["telegram_id"]))
        ban_line = (
            f"\n🚫 بن تا {human_duration(int(ban['seconds_left'] or 0))} دیگر"
            if ban and ban["banned_until"]
            else ("\n🚫 بن همیشگی" if ban else "")
        )
        await message.answer(
            profile_text(profile, title="👤 اطلاعات کاربر")
            + f"\n🆔 تلگرام: {profile['telegram_id']}\n"
            f"📌 وضعیت: {profile['state']}{ban_line}",
            reply_markup=admin_keyboard(),
        )
        return

    await db.set_state(message.from_user.id, db.STATE_ADMIN)
    await message.answer(ADMIN_PANEL_TEXT, reply_markup=admin_keyboard())


@router.callback_query(F.data.startswith(CB_ADMIN_BAN_PREFIX))
async def handle_admin_ban_apply(callback: CallbackQuery, config: Config) -> None:
    if not callback.from_user or not config.is_admin(callback.from_user.id):
        await callback.answer()
        return

    if not callback.data:
        await callback.answer()
        return

    raw = callback.data.removeprefix(CB_ADMIN_BAN_PREFIX).split(":")
    if len(raw) != 2 or not raw[0].lstrip("-").isdigit():
        await callback.answer("این دکمه معتبر نیست.", show_alert=True)
        return

    target_id, code = int(raw[0]), raw[1]
    if code not in BAN_DURATIONS:
        await callback.answer("این دکمه معتبر نیست.", show_alert=True)
        return

    durations = {
        "1h": timedelta(hours=1),
        "1d": timedelta(days=1),
        "7d": timedelta(days=7),
        "30d": timedelta(days=30),
    }
    banned_until = None
    if code in durations:
        banned_until = (
            datetime.now(timezone.utc) + durations[code]
        ).strftime("%Y-%m-%d %H:%M:%S")

    target = await db.ban_user(target_id, banned_until)
    if target is None:
        await callback.answer(USER_NOT_FOUND_TEXT, show_alert=True)
        return

    try:
        await callback.bot.send_message(
            target_id, f"🚫 شما به مدت {BAN_DURATIONS[code]} از ربات مسدود شدید."
        )
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.info("اطلاع بن به %s نرسید", target_id)

    # اگر وسط چت بود، طرف مقابل نباید در بلاتکلیفی بماند.
    partner_id = target.get("partner_id")
    if partner_id:
        try:
            await callback.bot.send_message(
                int(partner_id),
                "طرف مقابل چت را قطع کرد.",
                reply_markup=main_menu_keyboard(),
            )
        except (TelegramForbiddenError, TelegramBadRequest):
            logger.info("اطلاع قطع چت به %s نرسید", partner_id)

    label = BAN_DURATIONS[code]
    logger.info("ادمین %s کاربر %s را بن کرد (%s)", callback.from_user.id, target_id, code)
    await callback.answer("بن شد ✅")

    if callback.message:
        try:
            await callback.message.edit_text(
                f"🚫 {target['name'] or target_id} به مدت {label} بن شد."
            )
        except TelegramBadRequest:
            await callback.message.answer(
                f"🚫 {target['name'] or target_id} به مدت {label} بن شد."
            )
