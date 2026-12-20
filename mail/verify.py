from __future__ import annotations

from mail.send import send_mail


async def verify_mail(message: str, verify: str) -> None:
    await send_mail(message, to=verify)
