"""Detect media URLs and offer output formats."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.handlers.callbacks import register_link
from bot.utils.validators import extract_valid_url

router = Router(name="links")


@router.message(F.text | F.caption)
async def handle_link(message: Message) -> None:
    text = message.text or message.caption
    if not text:
        return

    url = extract_valid_url(text)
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
