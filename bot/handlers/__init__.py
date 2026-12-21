# -*- coding: utf-8 -*-
from aiogram import Router

from bot.handlers import admin, business, casino, city, crime, hospital, jobs, profile, salon, start, top


def get_routers() -> list[Router]:
    """Порядок важен: запасной обработчик (fallback) подключается последним."""
    return [
        admin.router,
        start.router,
        profile.router,
        business.router,
        crime.router,
        city.router,
        jobs.router,
        salon.router,
        casino.router,
        hospital.router,
        top.router,
        start.fallback_router,
    ]
