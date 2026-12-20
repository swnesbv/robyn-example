from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

from config.settings import BASE_DIR


def upload_dir(email: str) -> Path:
    # абсолютный путь, не зависящий от текущего каталога процесса
    return BASE_DIR / "static" / "upload" / email


async def del_user(email: str) -> None:
    directory = upload_dir(email)
    if directory.exists():
        # блокирующую файловую операцию уводим из event-loop
        await asyncio.to_thread(shutil.rmtree, directory, ignore_errors=True)
