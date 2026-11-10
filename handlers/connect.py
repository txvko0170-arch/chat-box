from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from keyboards import (
    BTN_CONNECT,
    CB_TARGET_BOY,
    CB_TARGET_FILTERED,
    CB_TARGET_GIRL,
    CB_TARGET_RANDOM,
    connect_target_keyboard,
)

router = Router(name="connect")

CHOOSE_TARGET_TEXT = (
    "🔗 اتصال به یک فرد ناشناس\n\n"
    "به چه کسی می‌خوای وصل بشی؟\n"
    "یکی از گزینه‌های زیر را انتخاب کن:"
)

TARGET_LABELS = {
    CB_TARGET_RANDOM: "جست و جوی تصادفی",
    CB_TARGET_GIRL: "جست و جوی دختر",
    CB_TARGET_BOY: "جست و جوی پسر",
    CB_TARGET_FILTERED: "جست و جوی فیلتر شده",
}


@router.message(F.text == BTN_CONNECT)
async def handle_connect(message: Message) -> None:
    await message.answer(CHOOSE_TARGET_TEXT, reply_markup=connect_target_keyboard())


@router.callback_query(F.data.in_(TARGET_LABELS))
async def handle_target_choice(callback: CallbackQuery) -> None:
    label = TARGET_LABELS[callback.data]
    await callback.answer()

    if callback.message:
        await callback.message.edit_text(
            f"{CHOOSE_TARGET_TEXT}\n\n"
            f"انتخاب تو: <b>{label}</b>\n"
            "این بخش به‌زودی به صف انتظار وصل می‌شود.",
            reply_markup=connect_target_keyboard(),
        )
