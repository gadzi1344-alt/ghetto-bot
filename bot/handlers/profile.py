# -*- coding: utf-8 -*-
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.handlers.start import need_start
from bot.keyboards.menus import kb
from bot.services import economy, image_gen
from bot.services.scenes import render_scene
from bot.utils.game_data import BUSINESSES, CARS, LOCATIONS, MAX_HP
from bot.utils.helpers import SEP, fmt, fmt_secs
from bot.utils.ui import ack, show

router = Router()


@router.message(Command("profile"))
@router.callback_query(F.data == "profile")
async def profile(event: Message | CallbackQuery, session, user):
    await ack(event)
    if user is None:
        return await need_start(event)

    bizs = await economy.get_businesses(session, user.id)
    top_text = None
    total_income = 0
    if bizs:
        best = max(bizs, key=lambda b: economy.income_per_hour(b.type, b.level))
        total_income = sum(economy.income_per_hour(b.type, b.level) for b in bizs)
        cfg = BUSINESSES[best.type]
        top_text = f"Топ-бизнес: {cfg['name']} ур.{best.level} (+{fmt(economy.income_per_hour(best.type, best.level))}$/ч)"
    lo, hi = economy.xp_bounds(user.level)
    loc = LOCATIONS[user.location]
    img = await image_gen.render_profile(
        user.nickname, user.money, user.hp, MAX_HP, user.level, user.xp, lo, hi, loc["name"], top_text
    )
    jail = economy.jail_left(user)
    car_line = f"\n🚗 Машина: {CARS[user.car]['name']} (+{round(CARS[user.car]['bonus'] * 100)}% к шансу)" if user.car in CARS else "\n🚗 Машины пока нет — загляни в автосалон"
    caption = (
        f"👤 <b>{user.nickname}</b>\n{SEP}\n"
        f"🏢 Бизнесов: {len(bizs)} · доход <b>{fmt(total_income)}$/ч</b>\n"
        f"🔫 Криминальный рейтинг: {user.crime_score}\n"
        f"🔥 Стрик бонуса: {user.bonus_streak} дн."
        f"{car_line}"
    )
    if jail:
        caption += f"\n🔒 В тюрьме ещё {fmt_secs(jail)}"
    await show(event, caption, kb([("🎁 Бонус", "bonus"), ("🏢 Бизнесы", "biz")], [("🏠 Меню", "menu")]), photo=img)


@router.message(Command("bonus"))
@router.callback_query(F.data == "bonus")
async def bonus(event: Message | CallbackQuery, session, user):
    if user is None:
        await ack(event)
        return await need_start(event)
    reward, info = await economy.claim_bonus(session, user)
    back = kb([("👤 Профиль", "profile"), ("🏠 Меню", "menu")])
    if reward is None:
        await ack(event, "Бонус уже получен", alert=False)
        text = (
            f"🎁 <b>Ежедневный бонус</b>\n{SEP}\n"
            f"Ты уже забирал бонус сегодня.\n⏳ Следующий через <b>{fmt_secs(info)}</b>\n\n"
            f"🔥 Текущий стрик: {user.bonus_streak} дн."
        )
    else:
        await ack(event, f"+{fmt(reward)}$")
        text = (
            f"🎁 <b>Ежедневный бонус</b>\n{SEP}\n"
            f"💵 Получено: <b>+{fmt(reward)}$</b>\n🔥 Стрик: <b>{info} дн.</b>\n\n"
            f"<i>Заходи каждый день — награда растёт!</i>"
        )
    img = await render_scene("bonus", "ЕЖЕДНЕВНЫЙ БОНУС", "Заходи каждый день")
    await show(event, text, back, photo=img)
