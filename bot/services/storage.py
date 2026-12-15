"""Isolated temporary download workspaces."""

from __future__ import annotations

import asyncio
import shutil
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator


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
        cleanup = asyncio.create_task(asyncio.to_thread(shutil.rmtree, work_dir))
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError:
            await cleanup
            raise
