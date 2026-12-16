"""Asynchronous yt-dlp integration."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Callable, Literal
from urllib.parse import urlsplit

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

ProgressHook = Callable[[dict[str, object]], None]
DownloadMode = Literal["video", "audio"]


class FileTooLargeError(RuntimeError):
    """Raised when a downloaded or processed file exceeds its configured cap."""


def _format_selector(mode: DownloadMode, max_bytes: int, is_tiktok: bool) -> str:
    if mode == "audio":
        return (
            f"bestaudio[filesize<={max_bytes}]/"
            f"bestaudio[filesize_approx<={max_bytes}]/"
            f"best[filesize<={max_bytes}]/"
            f"best[filesize_approx<={max_bytes}]/best"
        )
    if is_tiktok:
        return (
            f"best[format_id!*=download][filesize<={max_bytes}]/"
            f"best[format_id!*=download][filesize_approx<={max_bytes}]/"
            "best[format_id!*=download]"
        )
    video_cap = int(max_bytes * 0.85)
    audio_cap = int(max_bytes * 0.15)
    return (
        f"bestvideo[filesize<={video_cap}]+bestaudio[filesize<={audio_cap}]/"
        f"bestvideo[filesize_approx<={video_cap}]+bestaudio[filesize_approx<={audio_cap}]/"
        f"best[filesize<={max_bytes}]/best[filesize_approx<={max_bytes}]/best"
    )


def _run_download(
    url: str,
    destination: Path,
    mode: DownloadMode,
    max_file_size_bytes: int,
    cookies_path: Path | None,
    progress_hook: ProgressHook | None,
) -> None:
    parsed_url = urlsplit(url)
    host = (parsed_url.hostname or "").lower().rstrip(".")
    is_tiktok = host == "tiktok.com" or host.endswith(".tiktok.com")
    is_youtube = host in {"youtube.com", "youtu.be"} or host.endswith(".youtube.com")
    is_m3u8 = parsed_url.path.lower().endswith(".m3u8") or ".m3u8" in url.lower()
    options: dict[str, object] = {
        "format": _format_selector(mode, max_file_size_bytes, is_tiktok),
        "outtmpl": str(destination / "%(id)s.%(ext)s"),
        "noplaylist": True,
        "max_filesize": max_file_size_bytes,
        "overwrites": True,
        "quiet": True,
        "no_warnings": False,
        "nocolor": True,
        "retries": 3,
        "fragment_retries": 3,
        "progress_hooks": [progress_hook] if progress_hook is not None else [],
    }

    if mode == "video":
        options["merge_output_format"] = "mp4"
        options["postprocessors"] = [
            {"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}
        ]
    else:
        options["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ]

    if is_m3u8:
        options["concurrent_fragment_downloads"] = 8
        options["hls_prefer_native"] = True
        if parsed_url.scheme and parsed_url.netloc:
            options["http_headers"] = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
                "Referer": f"{parsed_url.scheme}://{parsed_url.netloc}/",
            }

    if is_tiktok:
        options["extractor_args"] = {
            "tiktok": {"api_hostname": ["api16-normal-c-useast1a.tiktokv.com"]}
        }
    elif is_youtube:
        options["extractor_args"] = {
            "youtube": {
                "player_client": ["android", "web"]
                if cookies_path is None
                else ["web", "mweb"]
            }
        }
    if cookies_path is not None:
        if not cookies_path.is_file():
            raise FileNotFoundError(f"Cookies file does not exist: {cookies_path}")
        options["cookiefile"] = str(cookies_path)

    with YoutubeDL(options) as downloader:
        result = downloader.download([url])
        if result != 0:
            raise DownloadError(f"yt-dlp exited with status {result}")


async def download_media(
    *,
    url: str,
    destination: Path,
    mode: DownloadMode,
    max_file_size_bytes: int,
    cookies_path: Path | None = None,
    progress_hook: ProgressHook | None = None,
) -> Path:
    """Download and post-process one URL without blocking the event loop."""
    destination.mkdir(parents=True, exist_ok=True)
    worker = asyncio.create_task(
        asyncio.to_thread(
            _run_download,
            url,
            destination,
            mode,
            max_file_size_bytes,
            cookies_path,
            progress_hook,
        )
    )
    try:
        await asyncio.shield(worker)
    except asyncio.CancelledError:
        # Wait for the non-cancellable worker before the request directory is removed.
        await asyncio.shield(worker)
        raise

    extensions = {".mp4"} if mode == "video" else {".mp3"}
    files = [
        path
        for path in destination.iterdir()
        if path.is_file() and path.suffix.lower() in extensions
    ]
    if not files:
        raise DownloadError("yt-dlp completed without producing a media file.")

    media_path = max(files, key=lambda path: path.stat().st_mtime)
    if media_path.stat().st_size > max_file_size_bytes:
        raise FileTooLargeError(
            f"The result exceeds the configured {max_file_size_bytes // 1_000_000} MB limit."
        )
    return media_path
