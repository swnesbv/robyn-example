from __future__ import annotations

import asyncio
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from db_config.settings import settings


def _send_sync(to: str, message: str) -> None:
    msg = MIMEMultipart()
    msg["From"] = settings.FROM
    msg["To"] = to
    msg["Subject"] = "Subscription"
    msg.attach(MIMEText(message, "plain", "utf-8"))

    # хост и порт — РАЗНЫЕ аргументы (было "smtp.gmail.com: 587" -> gaierror)
    with smtplib.SMTP(settings.MAIL_HOST, settings.MAIL_PORT, timeout=15) as server:
        server.starttls()
        server.login(settings.FROM, settings.MAIL_PASSWORD)
        server.sendmail(settings.FROM, [to], msg.as_string())


async def send_mail(message: str, to: str | None = None) -> None:
    # блокирующий SMTP — в отдельный поток, чтобы не стопорить event-loop
    await asyncio.to_thread(_send_sync, to or settings.TO_MAIL, str(message))
