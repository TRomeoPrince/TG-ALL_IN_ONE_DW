from __future__ import annotations

import unittest
from unittest.mock import AsyncMock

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


if __name__ == "__main__":
    unittest.main()
