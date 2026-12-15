from __future__ import annotations

import unittest
from unittest.mock import AsyncMock, MagicMock

from aiogram.types import Message

from bot.handlers.callbacks import _get_link, register_link
from bot.handlers.link_handler import handle_link


class HandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_extracts_link_from_media_caption(self) -> None:
        message = MagicMock(spec=Message)
        message.text = None
        message.caption = (
            "Check out this clip: "
            "[https://x.com/user/status/123456?s=20]"
            "(https://x.com/user/status/123456?s=20)"
        )
        message.answer = AsyncMock()

        await handle_link(message)

        message.answer.assert_awaited_once()
        args, kwargs = message.answer.call_args
        self.assertIn("Choose a download format", args[0])
        keyboard = kwargs.get("reply_markup")
        self.assertIsNotNone(keyboard)
        callback_data = keyboard.inline_keyboard[0][0].callback_data
        token = callback_data.split(":")[1]
        self.assertEqual(_get_link(token), "https://x.com/user/status/123456")

    def test_registered_link_remains_available_within_ttl(self) -> None:
        url = "[https://youtu.be/example](https://youtu.be/example)"
        token = register_link(url)

        self.assertEqual(_get_link(token), url)
        self.assertEqual(_get_link(token), url)


if __name__ == "__main__":
    unittest.main()
