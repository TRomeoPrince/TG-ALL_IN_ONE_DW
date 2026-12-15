"""Thread-safe throttled Telegram download progress updates."""

from __future__ import annotations

import asyncio
import logging
import threading
import time

from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.types import Message

logger = logging.getLogger(__name__)


def _format_size(value: object) -> str:
    if not isinstance(value, (int, float)) or value < 0:
        return "unknown"
    return f"{value / 1_000_000:.1f} MB"


class ThrottledProgress:
    """A yt-dlp worker-thread hook that edits the status at most every 3 seconds."""

    def __init__(self, message: Message, interval_seconds: float = 3.0) -> None:
        self._message = message
        self._loop = asyncio.get_running_loop()
        self._interval = interval_seconds
        self._last_update = 0.0
        self._lock = threading.Lock()
        self._closed = False
        self._tasks: set[asyncio.Task[None]] = set()

    def close(self) -> None:
        """Prevent further progress edits from being scheduled."""
        with self._lock:
            self._closed = True

    def __call__(self, status: dict[str, object]) -> None:
        if status.get("status") != "downloading":
            return

        now = time.monotonic()
        with self._lock:
            if self._closed or now - self._last_update < self._interval:
                return
            self._last_update = now

        downloaded = _format_size(status.get("downloaded_bytes"))
        total = _format_size(status.get("total_bytes") or status.get("total_bytes_estimate"))
        percent = status.get("_percent_str")
        percent_text = percent.strip() if isinstance(percent, str) else ""
        text = f"Downloading… {percent_text} ({downloaded} / {total})"
        try:
            self._loop.call_soon_threadsafe(self._schedule_edit, text)
        except RuntimeError:
            logger.warning("Skipped progress update because the event loop is closed")

    def _schedule_edit(self, text: str) -> None:
        if self._closed:
            return
        task = asyncio.create_task(self._edit(text))
        self._tasks.add(task)
        task.add_done_callback(self._finish_edit)

    async def _edit(self, text: str) -> None:
        if self._closed:
            return
        try:
            await self._message.edit_text(text)
        except TelegramRetryAfter as error:
            logger.warning(
                "Telegram rate-limited a progress update; skipping it for %s seconds",
                error.retry_after,
            )

    async def wait_for_pending(self) -> None:
        """Wait for scheduled status edits so they cannot overwrite the final status."""
        await asyncio.sleep(0)
        while self._tasks:
            await asyncio.gather(*tuple(self._tasks), return_exceptions=True)

    def _finish_edit(self, task: asyncio.Task[None]) -> None:
        self._tasks.discard(task)
        self._log_edit_failure(task)

    @staticmethod
    def _log_edit_failure(task: asyncio.Task[None]) -> None:
        if task.cancelled():
            return
        error = task.exception()
        if isinstance(error, TelegramAPIError):
            logger.warning(
                "Telegram rejected a progress update",
                exc_info=(type(error), error, error.__traceback__),
            )
        elif error is not None:
            logger.error(
                "Unexpected progress update failure",
                exc_info=(type(error), error, error.__traceback__),
            )
