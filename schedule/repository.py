from __future__ import annotations

from datetime import datetime, time

from sqlalchemy import select

from .models import Schedule


async def upcoming(session) -> list[Schedule]:
    stmt = await session.execute(
        select(Schedule)
        .where(Schedule.en_hour >= datetime.now())
        .order_by(Schedule.id.desc())
    )
    return list(stmt.scalars().all())


async def by_id(session, schedule_id: int, *, lock: bool = False) -> Schedule | None:
    query = select(Schedule).where(Schedule.id == schedule_id)
    if lock:
        query = query.with_for_update()  # защита от гонки при бронировании (PostgreSQL)
    stmt = await session.execute(query)
    return stmt.scalars().first()


def free_hours(schedule: Schedule) -> list[time]:
    hours = schedule.hours or []
    occupied = set(schedule.occupied or [])
    return sorted(set(hours) - occupied)  # сортировка: set давал случайный порядок
