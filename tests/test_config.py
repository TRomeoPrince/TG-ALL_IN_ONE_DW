from __future__ import annotations

import unittest

from bot.config import Settings


class ConfigTests(unittest.TestCase):
    def test_default_download_limit_supports_large_sources(self) -> None:
        settings = Settings(_env_file=None, bot_token="123456:ABC")
        self.assertEqual(settings.max_file_size_mb, 2000)
        self.assertEqual(settings.max_file_size_bytes, 2_000_000_000)

    def test_local_api_configuration_is_ignored(self) -> None:
        settings = Settings(
            _env_file=None,
            bot_token="123456:ABC",
            bot_api_url="http://localhost:8081",
        )
        self.assertFalse(hasattr(settings, "bot_api_url"))


if __name__ == "__main__":
    unittest.main()
