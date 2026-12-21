# -*- coding: utf-8 -*-
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.config import DB_PATH
from bot.database.models import Base

engine = create_async_engine(
    f"sqlite+aiosqlite:///{DB_PATH}",
    connect_args={"timeout": 30},
)


@event.listens_for(engine.sync_engine, "connect")
def _sqlite_pragmas(dbapi_conn, _record):
    """WAL + ожидание блокировки — чтобы бот и планировщик не мешали друг другу."""
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL")
    cur.execute("PRAGMA synchronous=NORMAL")
    cur.execute("PRAGMA busy_timeout=30000")
    cur.close()


SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


# Новые колонки, добавленные после первого релиза (чтобы старая база не ломалась)
_NEW_USER_COLUMNS = [("car", "VARCHAR(16)"), ("job_type", "VARCHAR(16)"), ("job_until", "DATETIME"), ("referrer_id", "INTEGER")]


async def init_db() -> None:
    """Создаём таблицы и добавляем недостающие колонки в старую базу."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        rows = (await conn.exec_driver_sql("PRAGMA table_info(users)")).fetchall()
        existing = {row[1] for row in rows}
        for name, ddl in _NEW_USER_COLUMNS:
            if name not in existing:
                await conn.exec_driver_sql(f"ALTER TABLE users ADD COLUMN {name} {ddl}")
