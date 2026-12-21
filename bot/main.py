# -*- coding: utf-8 -*-
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ErrorEvent

from aiogram.types import MenuButtonWebApp, WebAppInfo

from bot.config import ADMIN_IDS, BOT_TOKEN, DB_PATH, WEBAPP_URL
from bot.web.server import start_web
from bot.database.session import SessionLocal, init_db
from bot.handlers import get_routers
from bot.services import economy
from bot.services.scheduler import setup_scheduler
from bot.utils.middlewares import DbMiddleware, ThrottleMiddleware

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
log = logging.getLogger("bot")


async def on_error(event: ErrorEvent) -> bool:
    """Любая ошибка в обработчике: логируем и вежливо сообщаем игроку."""
    log.exception("Ошибка при обработке апдейта: %s", event.exception)
    try:
        upd = event.update
        if upd.callback_query:
            await upd.callback_query.answer("⚠️ Что-то пошло не так. Попробуй ещё раз.", show_alert=True)
        elif upd.message:
            await upd.message.answer("⚠️ Что-то пошло не так. Попробуй ещё раз или открой /menu")
    except Exception:
        pass
    return True


def build_dispatcher(throttle_rate: float = 0.7) -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    # Anti-flood и работа с БД — для сообщений и нажатий кнопок
    for observer in (dp.message, dp.callback_query):
        observer.outer_middleware(ThrottleMiddleware(rate=throttle_rate))
        observer.outer_middleware(DbMiddleware())
    for router in get_routers():
        dp.include_router(router)
    dp.errors.register(on_error)
    return dp


async def main() -> None:
    await init_db()
    async with SessionLocal() as session:
        await economy.load_settings(session)

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = build_dispatcher()

    scheduler = setup_scheduler()
    scheduler.start()

    me = await bot.get_me()
    log.info("Бот @%s запущен. БД: %s. Админов: %s", me.username, DB_PATH, len(ADMIN_IDS))
    if not ADMIN_IDS:
        log.warning("ADMIN_IDS пуст — админ-панель никому не доступна")

    runner = await start_web(me.username)
    if WEBAPP_URL:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Гетто", web_app=WebAppInfo(url=WEBAPP_URL)))
    else:
        log.warning("Нет домена: кнопка приложения скрыта (Railway → Networking → Generate Domain)")

    await bot.delete_webhook(drop_pending_updates=True)
    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await runner.cleanup()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        log.info("Бот остановлен")
