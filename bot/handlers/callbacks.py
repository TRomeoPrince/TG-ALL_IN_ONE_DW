"""Download action callbacks."""

from __future__ import annotations

import logging
import secrets
import time
from collections import OrderedDict
from html import escape
from pathlib import Path
from typing import Literal

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, FSInputFile, Message
from yt_dlp.utils import DownloadError

from bot.config import get_settings
from bot.services.downloader import FileTooLargeError, download_media
from bot.services.media_processor import (
    MediaProcessingError,
    TELEGRAM_SAFE_PART_BYTES,
    inspect_media,
    split_video_if_needed,
)
from bot.services.storage import save_to_local_downloads, temporary_download_dir
from bot.utils.progress import ThrottledProgress

logger = logging.getLogger(__name__)
router = Router(name="download_callbacks")

_LINK_TTL_SECONDS = 60 * 60
_MAX_STORED_LINKS = 10_000
_links: OrderedDict[str, tuple[str, float]] = OrderedDict()


def register_link(url: str) -> str:
    """Store a URL briefly and return a compact token for Telegram callbacks."""
    now = time.monotonic()
    expired = [token for token, (_, expiry) in _links.items() if expiry <= now]
    for token in expired:
        del _links[token]

    while len(_links) >= _MAX_STORED_LINKS:
        _links.popitem(last=False)

    token = secrets.token_urlsafe(9)
    _links[token] = (url, now + _LINK_TTL_SECONDS)
    return token


def _get_link(token: str) -> str | None:
    stored = _links.get(token)
    if stored is None:
        return None
    if stored[1] <= time.monotonic():
        _links.pop(token, None)
        return None
    return stored[0]


@router.callback_query(F.data.startswith("download:"))
async def download_callback(callback: CallbackQuery) -> None:
    if not callback.data or not isinstance(callback.message, Message):
        await callback.answer()
        return

    parts = callback.data.split(":")
    if len(parts) != 3 or parts[2] not in {"video", "audio"}:
        await callback.answer("This download button is invalid.", show_alert=True)
        return

    if parts[2] == "video":
        mode: Literal["video", "audio"] = "video"
    else:
        mode = "audio"
    url = _get_link(parts[1])
    if url is None:
        await callback.answer(
            "This link has expired. Send it again to start a new download.",
            show_alert=True,
        )
        return

    await callback.answer()
    status_message = callback.message
    settings = get_settings()
    progress = ThrottledProgress(status_message)
    saved_path: Path | None = None
    try:
        await status_message.edit_text("Starting download…")
        async with temporary_download_dir(settings.download_dir, callback.from_user.id) as work_dir:
            try:
                media_path = await download_media(
                    url=url,
                    destination=work_dir,
                    mode=mode,
                    max_file_size_bytes=settings.max_file_size_bytes,
                    cookies_path=settings.cookies_path,
                    progress_hook=progress,
                )
            finally:
                progress.close()
                await progress.wait_for_pending()

            if media_path.stat().st_size > settings.max_file_size_bytes:
                raise FileTooLargeError(
                    f"The result exceeds the {settings.max_file_size_mb} MB download limit."
                )

            if settings.local_save_dir is not None:
                saved_path = await save_to_local_downloads(
                    media_path,
                    settings.local_save_dir,
                )

            if mode == "video":
                parts = await split_video_if_needed(media_path, work_dir)
                for index, part in enumerate(parts, start=1):
                    info = await inspect_media(part, work_dir)
                    thumbnail = (
                        FSInputFile(info.thumbnail_path)
                        if info.thumbnail_path is not None
                        and info.thumbnail_path.stat().st_size <= 200_000
                        else None
                    )
                    await callback.bot.send_video(
                        chat_id=status_message.chat.id,
                        video=FSInputFile(part),
                        duration=info.duration,
                        width=info.width,
                        height=info.height,
                        thumbnail=thumbnail,
                        supports_streaming=True,
                        caption=(
                            f"Part {index}/{len(parts)}"
                            if len(parts) > 1
                            else "Downloaded media"
                        ),
                    )
            else:
                if media_path.stat().st_size > TELEGRAM_SAFE_PART_BYTES:
                    raise FileTooLargeError(
                        "The audio file exceeds Telegram's upload limit, "
                        "but the full file was saved locally."
                    )
                info = await inspect_media(media_path, work_dir)
                await callback.bot.send_audio(
                    chat_id=status_message.chat.id,
                    audio=FSInputFile(media_path),
                    duration=info.duration,
                    title=media_path.stem[:64],
                    caption="Downloaded audio",
                )

        if saved_path is not None:
            await status_message.edit_text(
                f"Upload complete. Saved full file to:\n"
                f"<code>{escape(str(saved_path))}</code>"
            )
        else:
            await status_message.edit_text("Upload complete. Temporary files have been removed.")
    except (
        DownloadError,
        FileTooLargeError,
        FileNotFoundError,
        MediaProcessingError,
        OSError,
        TelegramAPIError,
        ValueError,
    ) as error:
        progress.close()
        await progress.wait_for_pending()
        logger.exception("Download request failed for user %s", callback.from_user.id)
        try:
            error_message = (
                "Sorry, I couldn't complete that download: "
                + escape(str(error)[:500])
            )
            if saved_path is not None:
                error_message += (
                    "\nFull file saved locally to:\n"
                    f"<code>{escape(str(saved_path))}</code>"
                )
            await status_message.edit_text(
                error_message
            )
        except TelegramAPIError:
            logger.exception("Could not update the failed-download status message")
