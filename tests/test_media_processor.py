from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bot.services.media_processor import inspect_media


class MediaProcessorTests(unittest.IsolatedAsyncioTestCase):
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
