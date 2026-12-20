from __future__ import annotations

from datetime import datetime, time

from sqlalchemy import Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db_config.storage_config import (
    Base,
    intpk,
    chapter,
    affair,
    points,
    points_date,
    points_time,
    user_fk,
    created,
    TimeArray,
)


class Schedule(Base):
    __tablename__ = "schedule"

    id: Mapped[intpk]
    title: Mapped[chapter]
    description: Mapped[affair]
    owner: Mapped[user_fk]
    st_hour: Mapped[points]
    en_hour: Mapped[points]
    hours: Mapped[list[time] | None] = mapped_column(TimeArray, nullable=True)
    occupied: Mapped[list[time] | None] = mapped_column(TimeArray, nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[created]
    modified_at: Mapped[points] = mapped_column(onupdate=datetime.now)

    to_recording: Mapped[list["Recording"]] = relationship(
        back_populates="to_schedule_rel", lazy="raise_on_sql"
    )

    def __int__(self):
        return int(self.id)


class Recording(Base):
    __tablename__ = "recording"

    id: Mapped[intpk]
    owner: Mapped[user_fk]
    to_schedule: Mapped[int] = mapped_column(
        ForeignKey("schedule.id", ondelete="CASCADE"), nullable=False
    )
    record_d: Mapped[points_date]
    record_h: Mapped[points_time]
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[created]
    modified_at: Mapped[points] = mapped_column(onupdate=datetime.now)

    to_schedule_rel: Mapped["Schedule"] = relationship(
        back_populates="to_recording", lazy="raise_on_sql"
    )

    def __int__(self):
        return int(self.id)
