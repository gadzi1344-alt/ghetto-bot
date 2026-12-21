# -*- coding: utf-8 -*-
from datetime import datetime, timezone

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _now() -> datetime:
    """Текущее UTC-время без tzinfo (SQLite хранит наивные даты)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    nickname: Mapped[str] = mapped_column(String(32))
    # Ник в нижнем регистре (casefold) — для поиска и уникальности (SQLite lower() не знает кириллицу)
    nick_key: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    money: Mapped[int] = mapped_column(BigInteger, default=500)
    hp: Mapped[int] = mapped_column(Integer, default=100)
    level: Mapped[int] = mapped_column(Integer, default=1)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    location: Mapped[str] = mapped_column(String(16), default="ghetto")
    last_bonus: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    bonus_streak: Mapped[int] = mapped_column(Integer, default=0)
    is_banned: Mapped[bool] = mapped_column(default=False)
    jail_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_hp_update: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    crime_score: Mapped[int] = mapped_column(Integer, default=0)
    car: Mapped[str | None] = mapped_column(String(16), nullable=True)
    job_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    job_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    referrer_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)


class Business(Base):
    __tablename__ = "businesses"
    __table_args__ = (UniqueConstraint("owner_id", "type", name="uq_owner_type"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str] = mapped_column(String(16))
    level: Mapped[int] = mapped_column(Integer, default=1)
    last_collect: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    type: Mapped[str] = mapped_column(String(32))
    meta: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class AdminLog(Base):
    __tablename__ = "admin_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    admin_id: Mapped[int] = mapped_column(BigInteger)
    action: Mapped[str] = mapped_column(String(32))
    target_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    meta: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Setting(Base):
    """Глобальные настройки (например, множитель дохода бизнеса, который меняет админ)."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(64))
