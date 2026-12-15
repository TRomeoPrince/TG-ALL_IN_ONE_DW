"""Basic bot commands."""

from __future__ import annotations

from html import escape

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

router = Router(name="commands")


@router.message(CommandStart())
async def start_command(message: Message) -> None:
    name = escape(message.from_user.first_name) if message.from_user else "there"
    await message.answer(
        f"Hi, {name}! Send me a public media link and choose <b>Video (MP4)</b> "
        "or <b>Audio (MP3)</b>."
    )


@router.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(
        "<b>How to use</b>\n"
        "1. Send a supported public media URL.\n"
        "2. Choose Video (MP4) or Audio (MP3).\n"
        "3. Wait while I download and send the media.\n\n"
        "Downloads are temporary and removed after the upload finishes. "
        "The configured upload limit is 50 MB by default. Only download or "
        "share material you are authorized to use."
    )
