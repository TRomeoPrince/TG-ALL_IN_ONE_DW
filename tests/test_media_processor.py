from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bot.services.media_processor import inspect_media, split_video_if_needed


class MediaProcessorTests(unittest.IsolatedAsyncioTestCase):
    async def test_video_under_limit_is_returned_without_processing(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            media = Path(root) / "media.mp4"
            media.write_bytes(b"small media")
            with patch("bot.services.media_processor._run_process") as run_process:
                parts = await split_video_if_needed(media, Path(root))

        self.assertEqual(parts, [media])
        run_process.assert_not_awaited()

    async def test_oversized_video_is_split_and_parts_are_sorted(self) -> None:
        probe_output = json.dumps({"format": {"duration": "100"}}).encode()

        async def run_process(*arguments: str) -> tuple[int, bytes, bytes]:
            if arguments[0] == "ffprobe":
                return 0, probe_output, b""
            for name in ("part_002.mp4", "part_000.mp4", "part_001.mp4"):
                (Path(arguments[-1]).parent / name).write_bytes(b"part")
            return 0, b"", b""

        with tempfile.TemporaryDirectory() as root:
            work_dir = Path(root)
            media = work_dir / "large.mp4"
            with media.open("wb") as file:
                file.truncate(100)

            with patch(
                "bot.services.media_processor._run_process",
                side_effect=run_process,
            ) as process:
                parts = await split_video_if_needed(media, work_dir, max_part_bytes=30)

        self.assertEqual(
            [part.name for part in parts],
            ["part_000.mp4", "part_001.mp4", "part_002.mp4"],
        )
        ffmpeg_args = process.await_args_list[1].args
        self.assertIn("-c", ffmpeg_args)
        self.assertEqual(ffmpeg_args[ffmpeg_args.index("-c") + 1], "copy")
        self.assertEqual(ffmpeg_args[ffmpeg_args.index("-segment_time") + 1], "25")
        self.assertEqual(ffmpeg_args[ffmpeg_args.index("-map") + 1], "0")

    async def test_thumbnail_failure_does_not_prevent_media_inspection(self) -> None:
        probe_output = json.dumps(
            {
                "streams": [{"codec_type": "video", "width": 640, "height": 360}],
                "format": {"duration": "12.5"},
            }
        ).encode()

        async def run_process(*arguments: str) -> tuple[int, bytes, bytes]:
            if arguments[0] == "ffprobe":
                return 0, probe_output, b""
            return 1, b"", b"thumbnail extraction failed"

        with tempfile.TemporaryDirectory() as root:
            media = Path(root) / "media.mp4"
            media.write_bytes(b"media")
            with patch(
                "bot.services.media_processor._run_process",
                side_effect=run_process,
            ):
                with self.assertLogs("bot.services.media_processor", level="WARNING"):
                    info = await inspect_media(media, Path(root))

        self.assertEqual((info.width, info.height, info.duration), (640, 360, 12))
        self.assertIsNone(info.thumbnail_path)


if __name__ == "__main__":
    unittest.main()
