# -*- coding: utf-8 -*-
"""Планировщик: почасовой доход с бизнесов и чистка кеша картинок."""
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from bot.database.session import SessionLocal
from bot.services import economy, image_gen

log = logging.getLogger(__name__)


async def income_job() -> None:
    try:
        async with SessionLocal() as session:
            users, total = await economy.pay_all_income(session)
            await session.commit()
        log.info("Доход с бизнесов: игроков=%s, сумма=%s$", users, total)
    except Exception:
        log.exception("Ошибка начисления дохода")


async def cache_job() -> None:
    try:
        removed = image_gen.cleanup_cache()
        log.info("Кеш картинок очищен: удалено %s файлов", removed)
    except Exception:
        log.exception("Ошибка очистки кеша")


def setup_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(income_job, CronTrigger(minute=0), id="income", max_instances=1, coalesce=True)
    scheduler.add_job(cache_job, CronTrigger(hour=4, minute=15), id="cache", max_instances=1)
    return scheduler
