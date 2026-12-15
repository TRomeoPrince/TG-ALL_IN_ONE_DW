from __future__ import annotations

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock

from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import Message

from bot.utils.progress import ThrottledProgress


class ProgressTests(unittest.IsolatedAsyncioTestCase):
    async def test_rate_limit_is_logged_and_does_not_escape_progress_edit(self) -> None:
        message = AsyncMock(spec=Message)
        message.edit_text.side_effect = TelegramRetryAfter(
            method=None,
            message="Too Many Requests",
            retry_after=2,
        )
        progress = ThrottledProgress(message)

        with self.assertLogs("bot.utils.progress", level="WARNING") as captured:
            await progress._edit("Downloading...")

        self.assertIn("rate-limited", captured.output[0])

    async def test_close_waits_for_in_flight_edit_before_final_status(self) -> None:
        edit_started = asyncio.Event()
        finish_edit = asyncio.Event()
        edit_calls: list[str] = []
        message = MagicMock(spec=Message)
        edit_count = 0

        async def hold_edit(text: str) -> None:
            nonlocal edit_count
            edit_count += 1
            edit_calls.append(text)
            if edit_count > 1:
                return
            edit_started.set()
            await finish_edit.wait()

        message.edit_text = AsyncMock(side_effect=hold_edit)
        progress = ThrottledProgress(message, interval_seconds=0)
        progress({"status": "downloading", "downloaded_bytes": 1})
        await asyncio.wait_for(edit_started.wait(), timeout=1)

        progress.close()
        pending = asyncio.create_task(progress.wait_for_pending())
        await asyncio.sleep(0)
        self.assertFalse(pending.done())
        finish_edit.set()
        await pending

        await message.edit_text("Upload complete")
        self.assertEqual(edit_calls[-1], "Upload complete")


if __name__ == "__main__":
    unittest.main()
