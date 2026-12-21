# -*- coding: utf-8 -*-
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.handlers.start import need_start
from bot.keyboards.menus import kb
from bot.services import economy
from bot.services.scenes import render_scene
from bot.utils.game_data import HEAL_COST, MAX_HP, REGEN_SECONDS
from bot.utils.helpers import SEP, fmt, fmt_secs, hp_line
from bot.utils.ui import ack, show

router = Router()


@router.message(Command("hospital"))
@router.callback_query(F.data == "hosp")
async def hospital(event: Message | CallbackQuery, user):
    await ack(event)
    if user is None:
        return await need_start(event)
    missing = MAX_HP - user.hp
    text = (
        f"🏥 <b>Больница</b>\n{SEP}\n{hp_line(user.hp)}\n\n"
        f"🕒 Бесплатно: +1 HP каждые {REGEN_SECONDS // 60} мин"
    )
    rows = []
    if missing > 0:
        text += f" (до полного ≈ {fmt_secs(missing * REGEN_SECONDS)})"
        cost = missing * HEAL_COST
        text += f"\n💊 Платное лечение: {HEAL_COST}$ за 1 HP — до полного <b>{fmt(cost)}$</b>"
        rows.append([(f"💊 Вылечить за {fmt(cost)}$", "hosp:heal")])
    else:
        text += "\n\n✅ Ты здоров как бык."
    text += f"\n\n💵 Баланс: {fmt(user.money)}$"
    rows.append([("🏠 Меню", "menu")])
    img = await render_scene("hospital", "БОЛЬНИЦА", "Подлатаем — недорого")
    await show(event, text, kb(*rows), photo=img)


@router.callback_query(F.data == "hosp:heal")
async def heal(call: CallbackQuery, session, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    if user.hp >= MAX_HP:
        await ack(call, "Ты и так здоров")
    else:
        healed = await economy.heal(session, user)
        if healed:
            await ack(call, f"Вылечено: +{healed} HP", alert=True)
        else:
            await ack(call, f"Нужно хотя бы {HEAL_COST}$", alert=True)
    await hospital(call, user)
