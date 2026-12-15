"""Isolated temporary download workspaces."""

from __future__ import annotations

import asyncio
import logging
import shutil
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

logger = logging.getLogger(__name__)
_CLEANUP_RETRY_DELAYS = (0.2, 0.5, 1.0, 2.0)


def _remove_download_dir(work_dir: Path) -> None:
    for delay in _CLEANUP_RETRY_DELAYS:
        try:
            shutil.rmtree(work_dir)
            return
        except OSError as error:
            logger.warning(
                "Could not remove temporary directory %s; retrying in %.1f seconds: %s",
                work_dir,
                delay,
                error,
            )
            time.sleep(delay)

    try:
        shutil.rmtree(work_dir)
    except OSError as error:
        logger.warning(
            "Could not remove temporary directory %s after retries; ignoring cleanup errors: %s",
            work_dir,
            error,
        )
        shutil.rmtree(work_dir, ignore_errors=True)


@asynccontextmanager
async def temporary_download_dir(
    base_dir: Path,
    user_id: int,
) -> AsyncIterator[Path]:
    """Create a per-request directory and remove it when the operation ends."""
    await asyncio.to_thread(base_dir.mkdir, parents=True, exist_ok=True)
    work_dir = base_dir / f"{user_id}_{uuid.uuid4().hex}"
    await asyncio.to_thread(work_dir.mkdir, parents=False, exist_ok=False)
    try:
        yield work_dir
    finally:
        cleanup = asyncio.create_task(asyncio.to_thread(_remove_download_dir, work_dir))
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError:
            await cleanup
            raise
