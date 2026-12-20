# -*- coding: utf-8 -*-
import logging
import time

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message

from bot.database.session import SessionLocal
from bot.services import economy

log = logging.getLogger(__name__)


class ThrottleMiddleware(BaseMiddleware):
    """Anti-flood: не чаще одного действия за `rate` секунд от одного игрока (in-memory)."""

    def __init__(self, rate: float = 0.7):
        self.rate = rate
        self.last: dict[int, float] = {}

    async def __call__(self, handler, event, data):
        tg = getattr(event, "from_user", None)
        if tg is None:
            return await handler(event, data)
        t = time.monotonic()
        if t - self.last.get(tg.id, 0.0) < self.rate:
            if isinstance(event, CallbackQuery):
                try:
                    await event.answer("⏳ Не так быстро!")
                except Exception:
                    pass
            return None
        self.last[tg.id] = t
        if len(self.last) > 5000:  # чистим память от старых записей
            self.last = {k: v for k, v in self.last.items() if t - v < 60}
        return await handler(event, data)


class DbMiddleware(BaseMiddleware):
    """Открываем сессию БД на каждое событие, подгружаем игрока, проверяем бан."""

    async def __call__(self, handler, event, data):
        tg = getattr(event, "from_user", None)
        if tg is None:
            return await handler(event, data)
        async with SessionLocal() as session:
            user = await economy.get_user(session, tg.id)
            if user is not None:
                if user.is_banned:
                    text = "🚫 Ты забанен администрацией."
                    if isinstance(event, CallbackQuery):
                        await event.answer(text, show_alert=True)
                    elif isinstance(event, Message):
                        await event.answer(text)
                    return None
                economy.apply_regen(user)
                if user.username != tg.username:
                    user.username = tg.username
            data["session"] = session
            data["user"] = user
            try:
                result = await handler(event, data)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise
