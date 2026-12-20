# -*- coding: utf-8 -*-
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.handlers.start import need_start
from bot.keyboards.menus import kb
from bot.services import economy
from bot.utils.game_data import LOCATIONS
from bot.utils.helpers import SEP, fmt
from bot.utils.ui import ack, show

router = Router()


@router.message(Command("city"))
@router.callback_query(F.data == "city")
async def city_menu(event: Message | CallbackQuery, user):
    await ack(event)
    if user is None:
        return await need_start(event)
    lines, rows = [], []
    for key, loc in LOCATIONS.items():
        here = "📍 " if key == user.location else ""
        price = "бесплатно" if loc["cost"] == 0 else f"{fmt(loc['cost'])}$"
        lines.append(
            f"{here}{loc['emoji']} <b>{loc['name']}</b> — награды ×{loc['reward']}, шанс {loc['success'] * 100:+.0f}%\n"
            f"   <i>{loc['desc']}</i> (ур. {loc['min_level']}+, переезд: {price})"
        )
        if key != user.location:
            rows.append([(f"{loc['emoji']} {loc['name']} — {price}", f"city:go:{key}")])
    rows.append([("🏠 Меню", "menu")])
    text = (
        f"🗺 <b>Районы</b>\n{SEP}\n" + "\n".join(lines) +
        f"\n{SEP}\n💵 Баланс: <b>{fmt(user.money)}$</b>\n<i>Чем богаче район, тем выше награды — и тем злее копы.</i>"
    )
    await show(event, text, kb(*rows))


@router.callback_query(F.data.startswith("city:go:"))
async def city_go(call: CallbackQuery, session, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    key = call.data.split(":")[2]
    loc = LOCATIONS.get(key)
    if not loc or key == user.location:
        return await ack(call)
    if economy.jail_left(user):
        return await ack(call, "🔒 Из тюрьмы никуда не уедешь", alert=True)
    if user.level < loc["min_level"]:
        return await ack(call, f"🔒 Нужен {loc['min_level']} уровень", alert=True)
    if user.money < loc["cost"]:
        return await ack(call, f"Не хватает {fmt(loc['cost'] - user.money)}$ на дорогу", alert=True)
    if loc["cost"]:
        await economy.change_money(session, user, -loc["cost"], "travel", loc["name"])
    user.location = key
    await ack(call, f"Ты переехал: {loc['name']}")
    await city_menu(call, user)
