"""FFmpeg probing and Telegram-friendly thumbnail generation."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

TELEGRAM_SAFE_PART_BYTES = 48_000_000


class MediaProcessingError(RuntimeError):
    """Raised when FFmpeg cannot inspect or prepare a media file."""


@dataclass(frozen=True, slots=True)
class MediaInfo:
    width: int | None
    height: int | None
    duration: int
    thumbnail_path: Path | None


def ensure_ffmpeg_available() -> None:
    """Fail at startup when the required FFmpeg executables are unavailable."""
    missing = [binary for binary in ("ffmpeg", "ffprobe") if shutil.which(binary) is None]
    if missing:
        raise RuntimeError(
            "Missing required executable(s): "
            + ", ".join(missing)
            + ". Install FFmpeg and ensure both binaries are on PATH."
        )


async def _run_process(*arguments: str) -> tuple[int, bytes, bytes]:
    try:
        process = await asyncio.create_subprocess_exec(
            *arguments,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except OSError as error:
        raise MediaProcessingError(f"Could not start {arguments[0]}: {error}") from error

    stdout, stderr = await process.communicate()
    return process.returncode or 0, stdout, stderr


async def inspect_media(media_path: Path, work_dir: Path) -> MediaInfo:
    """Read media dimensions and duration, creating a small video thumbnail."""
    code, stdout, stderr = await _run_process(
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,width,height",
        "-of",
        "json",
        str(media_path),
    )
    if code != 0:
        raise MediaProcessingError(
            f"ffprobe failed: {stderr.decode('utf-8', errors='replace').strip()}"
        )

    try:
        probe: dict[str, Any] = json.loads(stdout)
        streams = probe.get("streams", [])
        video_stream = next(
            (stream for stream in streams if stream.get("codec_type") == "video"),
            None,
        )
        raw_duration = probe.get("format", {}).get("duration", 0)
        duration_value = float(raw_duration)
        duration = max(0, int(duration_value)) if math.isfinite(duration_value) else 0
        width = int(video_stream["width"]) if video_stream and video_stream.get("width") else None
        height = int(video_stream["height"]) if video_stream and video_stream.get("height") else None
    except (KeyError, TypeError, ValueError, StopIteration) as error:
        raise MediaProcessingError("ffprobe returned invalid media metadata.") from error

    thumbnail_path: Path | None = None
    if video_stream is not None:
        thumbnail_path = work_dir / "thumbnail.jpg"
        seek = max(0, duration // 2)
        try:
            thumb_code, _, thumb_stderr = await _run_process(
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                str(seek),
                "-i",
                str(media_path),
                "-frames:v",
                "1",
                "-vf",
                "scale=320:320:force_original_aspect_ratio=decrease",
                "-q:v",
                "6",
                "-y",
                str(thumbnail_path),
            )
            if thumb_code != 0 or not thumbnail_path.is_file():
                detail = thumb_stderr.decode("utf-8", errors="replace").strip()
                logger.warning("Could not create video thumbnail: %s", detail or "ffmpeg failed")
                thumbnail_path = None
        except MediaProcessingError as error:
            logger.warning("Could not create video thumbnail: %s", error)
            thumbnail_path = None

    return MediaInfo(
        width=width,
        height=height,
        duration=duration,
        thumbnail_path=thumbnail_path,
    )


async def split_video_if_needed(
    media_path: Path,
    work_dir: Path,
    max_part_bytes: int = TELEGRAM_SAFE_PART_BYTES,
) -> list[Path]:
    """Split oversized video into losslessly remuxed-size parts for cloud uploads."""
    media_size = media_path.stat().st_size
    if media_size <= max_part_bytes:
        return [media_path]
    if max_part_bytes <= 0:
        raise ValueError("max_part_bytes must be greater than zero.")

    code, stdout, stderr = await _run_process(
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(media_path),
    )
    if code != 0:
        raise MediaProcessingError(
            f"ffprobe failed while preparing video split: "
            f"{stderr.decode('utf-8', errors='replace').strip()}"
        )

    try:
        probe: dict[str, Any] = json.loads(stdout)
        duration = float(probe["format"]["duration"])
    except (KeyError, TypeError, ValueError) as error:
        raise MediaProcessingError("ffprobe returned invalid video duration.") from error
    if not math.isfinite(duration) or duration <= 0:
        raise MediaProcessingError("ffprobe returned an invalid video duration.")

    num_parts = math.ceil(media_size / (max_part_bytes * 0.90))
    segment_seconds = max(10, math.ceil(duration / num_parts))
    output_pattern = work_dir / "part_%03d.mp4"
    split_code, _, split_stderr = await _run_process(
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(media_path),
        "-c",
        "copy",
        "-map",
        "0",
        "-f",
        "segment",
        "-segment_time",
        str(segment_seconds),
        "-reset_timestamps",
        "1",
        str(output_pattern),
    )
    if split_code != 0:
        raise MediaProcessingError(
            "ffmpeg failed while splitting video: "
            + split_stderr.decode("utf-8", errors="replace").strip()
        )

    parts = sorted(work_dir.glob("part_*.mp4"))
    if not parts:
        raise MediaProcessingError("ffmpeg completed without producing split video parts.")
    return parts
