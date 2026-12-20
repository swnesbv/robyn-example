from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from db_config.storage_config import Base, intpk, affair, created, user_fk


class MessageChat(Base):
    __tablename__ = "message_ch"

    id: Mapped[intpk]
    message: Mapped[affair]  # Text, nullable — типизация согласована
    created_at: Mapped[created]
    owner: Mapped[user_fk]
    owner_email: Mapped[str] = mapped_column(String(120), nullable=False)

    def __str__(self):
        return str(self.id)