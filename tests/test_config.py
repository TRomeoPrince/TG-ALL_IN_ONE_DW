from __future__ import annotations

import unittest

from bot.config import Settings


class ConfigTests(unittest.TestCase):
    def test_defaults_and_bot_api_url_normalization(self) -> None:
        settings = Settings(
            _env_file=None,
            bot_token="123456:ABC",
            bot_api_url=" http://localhost:8081/// ",
        )
        self.assertEqual(settings.max_file_size_mb, 2000)
        self.assertEqual(settings.max_file_size_bytes, 2_000_000_000)
        self.assertEqual(settings.bot_api_url, "http://localhost:8081")

    def test_blank_bot_api_url_becomes_none(self) -> None:
        settings = Settings(_env_file=None, bot_token="123456:ABC", bot_api_url="   ")
        self.assertIsNone(settings.bot_api_url)


if __name__ == "__main__":
    unittest.main()
