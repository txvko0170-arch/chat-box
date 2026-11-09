from __future__ import annotations

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from keyboards import main_menu_keyboard

router = Router(name="start")

WELCOME_TEXT = (
    "سلام {name} 👋\n\n"
    "به ربات چت و سرگرمی خوش آمدی.\n"
    "اینجا می‌تونی با آدم‌های ناشناس هم‌صحبت بشی و سرگرم بشی.\n\n"
    "برای شروع یکی از دکمه‌های پایین صفحه را انتخاب کن."
)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    name = message.from_user.first_name if message.from_user else "دوست"
    await message.answer(WELCOME_TEXT.format(name=name), reply_markup=main_menu_keyboard())
