"""Detect media URLs and offer output formats."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.handlers.callbacks import register_link
from bot.utils.validators import extract_valid_url

router = Router(name="links")


@router.message(F.text & ~F.text.startswith("/"))
async def handle_link(message: Message) -> None:
    if not message.text:
        return

    url = extract_valid_url(message.text)
    if url is None:
        return

    token = register_link(url)
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Video (MP4)",
                    callback_data=f"download:{token}:video",
                ),
                InlineKeyboardButton(
                    text="Audio (MP3)",
                    callback_data=f"download:{token}:audio",
                ),
            ]
        ]
    )
    await message.answer("Choose a download format:", reply_markup=keyboard)
