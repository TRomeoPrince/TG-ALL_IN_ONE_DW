from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

from bot.services.storage import temporary_download_dir


class StorageTests(unittest.IsolatedAsyncioTestCase):
    async def test_cleanup_retries_file_lock_then_falls_back_without_raising(self) -> None:
        original_rmtree = shutil.rmtree
        attempts = 0
        fallback_used = False

        def locked_until_fallback(path: Path, **kwargs: object) -> None:
            nonlocal attempts, fallback_used
            if kwargs.get("ignore_errors") is True:
                fallback_used = True
                original_rmtree(path, ignore_errors=True)
                return
            attempts += 1
            raise OSError(32, "The process cannot access the file because it is being used")

        with tempfile.TemporaryDirectory() as root:
            base_dir = Path(root) / "downloads"
            with (
                patch("bot.services.storage.shutil.rmtree", side_effect=locked_until_fallback),
                patch("bot.services.storage.time.sleep") as sleep,
                self.assertLogs("bot.services.storage", level="WARNING") as logs,
            ):
                async with temporary_download_dir(base_dir, 42) as work_dir:
                    (work_dir / "video.mp4").write_bytes(b"media")

            self.assertEqual(attempts, 5)
            self.assertTrue(fallback_used)
            self.assertEqual(
                sleep.call_args_list,
                [call(0.2), call(0.5), call(1.0), call(2.0)],
            )
            self.assertTrue(any("ignoring cleanup errors" in line for line in logs.output))
            self.assertEqual(list(base_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
