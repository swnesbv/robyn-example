from __future__ import annotations

from datetime import datetime, date, time
from typing import Annotated

from sqlalchemy import String, Text, DateTime, Date, Time, ForeignKey, JSON, event
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncAttrs, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, mapped_column
from sqlalchemy.types import TypeDecorator

from db_config.settings import settings


engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,  # переподключение «протухших» соединений
)
async_session = async_sessionmaker(engine, expire_on_commit=False)

# ON DELETE CASCADE в SQLite работает только с включённым PRAGMA foreign_keys
if settings.DATABASE_URL.startswith("sqlite"):

    @event.listens_for(engine.sync_engine, "connect")
    def _sqlite_fk_on(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def _to_time(value) -> time:
    if isinstance(value, time):
        return value
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(value, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"invalid time value: {value!r}")


class TimeArray(TypeDecorator):
    """Список datetime.time: ARRAY(Time) на PostgreSQL, JSON на остальных (SQLite)."""

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(ARRAY(Time))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        value = [_to_time(v) for v in value]
        if dialect.name == "postgresql":
            return value
        return [v.strftime("%H:%M:%S") for v in value]

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value
        return [_to_time(v) for v in value]


class Base(AsyncAttrs, DeclarativeBase):
    pass


intpk = Annotated[int, mapped_column(primary_key=True, index=True)]
chapter = Annotated[str, mapped_column(String(30), unique=True, index=True)]
affair = Annotated[str | None, mapped_column(Text, nullable=True)]
pictures = Annotated[str | None, mapped_column(String(255), nullable=True)]

points = Annotated[datetime | None, mapped_column(DateTime, nullable=True)]
points_date = Annotated[date | None, mapped_column(Date, nullable=True)]
points_time = Annotated[time | None, mapped_column(Time, nullable=True)]
# created_at: NOT NULL с дефолтом — раньше мог остаться NULL
created = Annotated[datetime, mapped_column(DateTime, default=datetime.now, nullable=False)]

user_fk = Annotated[
    int, mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
]