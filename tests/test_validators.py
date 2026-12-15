from __future__ import annotations

import unittest

from bot.utils.validators import extract_valid_url, sanitize_url


class URLValidatorTests(unittest.TestCase):
    def test_removes_tracking_parameters_and_keeps_video_parameters(self) -> None:
        url = sanitize_url(
            "https://www.instagram.com/reel/abc/"
            "?igsh=tracking&si=tracking&s=20&utm_source=share&v=123"
        )
        self.assertEqual(url, "https://www.instagram.com/reel/abc/?v=123")

    def test_extracts_the_first_valid_url(self) -> None:
        self.assertEqual(
            extract_valid_url("http://localhost/private https://youtu.be/abc?s=20"),
            "https://youtu.be/abc",
        )

    def test_extracts_url_surrounded_by_caption_text_and_punctuation(self) -> None:
        self.assertEqual(
            extract_valid_url("Watch this: https://youtu.be/abc?si=tracking (great clip!)"),
            "https://youtu.be/abc",
        )

    def test_rejects_non_http_urls_credentials_and_private_addresses(self) -> None:
        for url in (
            "file:///etc/passwd",
            "https://user:password@example.com/video",
            "http://localhost/video",
            "http://127.0.0.1/video",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                sanitize_url(url)


if __name__ == "__main__":
    unittest.main()
