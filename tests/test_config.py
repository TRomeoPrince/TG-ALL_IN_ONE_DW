from __future__ import annotations

import unittest
from pathlib import Path

from bot.config import Settings


class ConfigTests(unittest.TestCase):
    def test_defaults_include_2gb_limit_and_user_downloads_dir(self) -> None:
        settings = Settings(_env_file=None, bot_token="123456:ABC")
        self.assertEqual(settings.max_file_size_mb, 2000)
        self.assertEqual(settings.max_file_size_bytes, 2_000_000_000)
        self.assertEqual(settings.local_save_dir, Path.home() / "Downloads")

    def test_blank_local_save_dir_becomes_none(self) -> None:
        settings = Settings(
            _env_file=None,
            bot_token="123456:ABC",
            local_save_dir="   ",
        )
        self.assertIsNone(settings.local_save_dir)


if __name__ == "__main__":
    unittest.main()
