from contextlib import suppress

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message

from bot.screens import Screen


async def show(event: CallbackQuery | Message, screen: Screen) -> None:
    """Tugma bosilganda xabar joyida yangilanadi, buyruqda yangi xabar yuboriladi."""
    text, keyboard = screen
    if isinstance(event, Message):
        await event.answer(text, reply_markup=keyboard)
        return
    if isinstance(event.message, Message):
        with suppress(TelegramBadRequest):  # "message is not modified"
            await event.message.edit_text(text, reply_markup=keyboard)
    await event.answer()
