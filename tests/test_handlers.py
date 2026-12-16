from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from aiogram.types import Message

from bot.handlers.callbacks import _get_link, download_callback, register_link
from bot.handlers.link_handler import handle_link
from bot.services.media_processor import MediaInfo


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

    async def test_video_is_saved_unsplit_before_parts_are_uploaded(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            download_dir = root_path / "temp_downloads"
            save_dir = root_path / "Downloads"
            source = root_path / "episode.mp4"
            source.write_bytes(b"full unsplit video")
            settings = SimpleNamespace(
                download_dir=download_dir,
                local_save_dir=save_dir,
                max_file_size_bytes=1_000,
                max_file_size_mb=1,
                cookies_path=None,
            )
            status_edits: list[str] = []
            status_message = MagicMock(spec=Message)
            status_message.chat = SimpleNamespace(id=100)

            async def edit_status(text: str) -> None:
                status_edits.append(text)

            status_message.edit_text = AsyncMock(side_effect=edit_status)
            telegram_bot = SimpleNamespace(send_video=AsyncMock())
            callback = SimpleNamespace(
                data=f"download:{register_link('https://example.com/video')}:video",
                message=status_message,
                from_user=SimpleNamespace(id=42),
                bot=telegram_bot,
                answer=AsyncMock(),
            )

            async def fake_split(
                media_path: Path,
                work_dir: Path,
                max_part_bytes: int = 48_000_000,
            ) -> list[Path]:
                parts = [work_dir / "part_000.mp4", work_dir / "part_001.mp4"]
                for part in parts:
                    part.write_bytes(b"part")
                return parts

            with (
                patch("bot.handlers.callbacks.get_settings", return_value=settings),
                patch("bot.handlers.callbacks.download_media", new_callable=AsyncMock) as download,
                patch(
                    "bot.handlers.callbacks.split_video_if_needed",
                    side_effect=fake_split,
                ),
                patch(
                    "bot.handlers.callbacks.inspect_media",
                    new_callable=AsyncMock,
                    return_value=MediaInfo(640, 360, 10, None),
                ),
            ):
                download.return_value = source
                await download_callback(callback)

            saved_file = save_dir / "episode.mp4"
            self.assertEqual(saved_file.read_bytes(), b"full unsplit video")
            self.assertEqual(telegram_bot.send_video.await_count, 2)
            self.assertEqual(
                [call.kwargs["caption"] for call in telegram_bot.send_video.await_args_list],
                ["Part 1/2", "Part 2/2"],
            )
            self.assertIn(str(saved_file), status_edits[-1])
            self.assertEqual(list(download_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
