from __future__ import annotations

import secrets
import string
from datetime import datetime, time

from sqlalchemy import select

from account.models import User
from account.security import hash_password
from chat.models import MessageChat
from schedule.models import Schedule, Recording

from db_config.storage_config import Base, engine, async_session


def get_random_string(length: int = 32) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


async def on_app_startup() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        # идемпотентность: повторный запуск не падает на unique-ограничениях
        if (await session.execute(select(User.id).limit(1))).first():
            return

        password_hash = hash_password("password")
        now = datetime.now()

        one = User(
            name="one",
            email="one@example.com",
            password=password_hash,
            is_admin=True,
            is_active=True,
            privileged=True,
            email_verified=True,
        )
        two = User(
            name="two",
            email="two@example.com",
            password=password_hash,
            is_active=True,
            privileged=True,
            email_verified=True,
        )
        three = User(
            name="three",
            email="three@example.com",
            password=password_hash,
            is_active=True,
            email_verified=True,
        )
        four = User(
            name="four",
            email="four@example.com",
            password=password_hash,
            is_active=True,
            email_verified=True,
        )
        session.add_all([one, two, three, four])
        await session.flush()  # id генерирует БД: последовательности PG не рассинхронизируются

        sch = Schedule(
            title="title 01",
            description="description 01",
            owner=one.id,
            st_hour=now.replace(hour=9, minute=0, second=0, microsecond=0),
            en_hour=now.replace(hour=18, minute=0, second=0, microsecond=0),
            hours=[time(10, 0), time(11, 0), time(12, 0)],
        )
        session.add_all(
            [
                MessageChat(
                    message="message 01 for one", owner=one.id, owner_email=one.email
                ),
                MessageChat(
                    message="message 02 for two", owner=two.id, owner_email=two.email
                ),
                sch,
            ]
        )
        await session.flush()
        session.add(
            Recording(
                owner=one.id,
                to_schedule=sch.id,
                record_d=now.date(),
                record_h=time(10, 0),
            )
        )
        await session.commit()  # один коммит; engine.dispose() здесь не нужен


async def on_app_shutdown() -> None:
    # раньше здесь был drop_all — уничтожение данных при каждом выключении!
    await engine.dispose()
