from __future__ import annotations

import asyncio
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from yt_dlp import YoutubeDL

from bot.services.downloader import (
    FileTooLargeError,
    _format_selector,
    _run_download,
    download_media,
)
from bot.services.storage import temporary_download_dir


class DownloaderTests(unittest.IsolatedAsyncioTestCase):
    def test_video_selector_splits_budget_and_accepts_approximate_sizes(self) -> None:
        selector = _format_selector("video", 50_000_000, False)
        self.assertIn("filesize<=42500000", selector)
        self.assertIn("filesize<=7500000", selector)
        self.assertIn("filesize_approx<=42500000", selector)
        self.assertIn("filesize_approx<=7500000", selector)
        self.assertNotIn("ext=mp4", selector)
        self.assertNotIn("ext=m4a", selector)

        downloader = YoutubeDL({"quiet": True})
        downloader.build_format_selector(selector)
        downloader.close()

    def test_audio_selector_prefers_audio_only_formats(self) -> None:
        selector = _format_selector("audio", 50_000_000, False)
        self.assertEqual(
            selector,
            "bestaudio[filesize<=50000000]/"
            "bestaudio[filesize_approx<=50000000]/"
            "best[filesize<=50000000]/"
            "best[filesize_approx<=50000000]/best",
        )

        downloader = YoutubeDL({"quiet": True})
        downloader.build_format_selector(selector)
        downloader.close()

    def test_tiktok_selector_excludes_watermarked_download_formats(self) -> None:
        selector = _format_selector("video", 50_000_000, True)
        self.assertEqual(selector.count("format_id!*=download"), 3)
        self.assertIn("filesize_approx<=50000000", selector)

        downloader = YoutubeDL({"quiet": True})
        downloader.build_format_selector(selector)
        downloader.close()

    def test_youtube_options_disable_color_and_select_clients(self) -> None:
        for url, cookie_file, expected_clients in (
            ("https://www.youtube.com/watch?v=example", None, ["android", "web"]),
            ("https://youtu.be/example", "cookies.txt", ["web", "mweb"]),
        ):
            with self.subTest(cookie_file=cookie_file), tempfile.TemporaryDirectory() as root:
                cookies_path = None
                if cookie_file is not None:
                    cookies_path = Path(root) / cookie_file
                    cookies_path.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")

                downloader = MagicMock()
                downloader.__enter__.return_value = downloader
                downloader.download.return_value = 0
                with patch("bot.services.downloader.YoutubeDL", return_value=downloader) as factory:
                    _run_download(
                        url,
                        Path(root),
                        "video",
                        50_000_000,
                        cookies_path,
                        None,
                    )

                options = factory.call_args.args[0]
                self.assertTrue(options["nocolor"])
                self.assertEqual(
                    options["extractor_args"]["youtube"]["player_client"],
                    expected_clients,
                )

    async def test_rejects_output_over_the_configured_cap(self) -> None:
        def create_large_file(
            url: str,
            destination: Path,
            mode: str,
            max_file_size_bytes: int,
            cookies_path: Path | None,
            progress_hook: object,
        ) -> None:
            (destination / "video.mp4").write_bytes(b"too large")

        with tempfile.TemporaryDirectory() as root:
            with patch("bot.services.downloader._run_download", side_effect=create_large_file):
                with self.assertRaises(FileTooLargeError):
                    await download_media(
                        url="https://example.com/video",
                        destination=Path(root),
                        mode="video",
                        max_file_size_bytes=4,
                    )

    async def test_cancellation_waits_for_worker_before_temp_cleanup(self) -> None:
        started = threading.Event()
        release = threading.Event()

        def blocking_download(
            url: str,
            destination: Path,
            mode: str,
            max_file_size_bytes: int,
            cookies_path: Path | None,
            progress_hook: object,
        ) -> None:
            started.set()
            if not release.wait(timeout=5):
                raise TimeoutError("test worker was not released")
            (destination / "video.mp4").write_bytes(b"video")

        with tempfile.TemporaryDirectory() as root:
            base_dir = Path(root) / "downloads"

            async def request() -> None:
                async with temporary_download_dir(base_dir, 42) as work_dir:
                    await download_media(
                        url="https://example.com/video",
                        destination=work_dir,
                        mode="video",
                        max_file_size_bytes=100,
                    )

            with patch("bot.services.downloader._run_download", side_effect=blocking_download):
                task = asyncio.create_task(request())
                self.assertTrue(await asyncio.to_thread(started.wait, 2))
                task.cancel()
                await asyncio.sleep(0)
                self.assertFalse(task.done())
                release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await task

            self.assertEqual(list(base_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
