# -*- coding: utf-8 -*-
from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot.handlers.start import need_start
from bot.keyboards.menus import kb
from bot.services import economy, scenes
from bot.utils.game_data import CAR_RESALE, CARS, PLACES
from bot.utils.helpers import SEP, fmt
from bot.utils.ui import ack, show

router = Router()


def _in_salon(user) -> bool:
    return "salon" in PLACES.get(user.location, [])


def _catalog(user) -> dict:
    return {k: c for k, c in CARS.items() if not c["elite_only"] or user.location == "elite"}


async def _no_salon(call: CallbackQuery) -> None:
    await ack(call, "🚗 Автосалон есть только в Центре и Элитном районе. Поезжай туда!", alert=True)


@router.callback_query(F.data == "salon")
async def salon_menu(call: CallbackQuery, user):
    await ack(call)
    if user is None:
        return await need_start(call)
    if not _in_salon(user):
        return await _no_salon(call)
    rows = []
    lines = []
    for key, car in _catalog(user).items():
        mark = " ✅" if user.car == key else ""
        lines.append(f"🚗 <b>{car['name']}</b> — {fmt(car['price'])}$ · +{round(car['bonus'] * 100)}% к шансу{mark}")
        rows.append([(f"🚗 {car['name']} — {fmt(car['price'])}$", f"sal:view:{key}")])
    if user.car in CARS:
        rows.append([(f"💸 Продать свою ({fmt(int(CARS[user.car]['price'] * CAR_RESALE))}$)", "sal:sell")])
    rows.append([("🌆 Город", "city")])
    tip = "" if user.location == "elite" else "\n<i>Премиум-машины продают только в Элитном районе 💎</i>"
    text = (
        f"🚗 <b>Автосалон</b>\n{SEP}\n" + "\n".join(lines) +
        f"\n{SEP}\n💵 Баланс: <b>{fmt(user.money)}$</b>\n"
        f"<i>Машина повышает шанс всех дел и делает проезд по городу бесплатным. "
        f"Старую примут в трейд-ин за {round(CAR_RESALE * 100)}%.</i>{tip}"
    )
    img = await scenes.render_scene("salon", "АВТОСАЛОН", "Тачка — лицо бандита")
    await show(call, text, kb(*rows), photo=img)


async def _view(call: CallbackQuery, user, key: str) -> None:
    car = CARS[key]
    if user.car == key:
        status, rows = "Твоя машина", [[("💸 Продать", "sal:sell")]]
    else:
        trade = int(CARS[user.car]["price"] * CAR_RESALE) if user.car in CARS else 0
        cost = car["price"] - trade
        status = "В продаже"
        label = f"🛒 Купить за {fmt(cost)}$" + (" (с трейд-ином)" if trade else "")
        rows = [[(label, f"sal:buy:{key}")]]
    rows.append([("◀️ В автосалон", "salon")])
    img = await scenes.render_car(key, status)
    text = (
        f"🚗 <b>{car['name']}</b>\n{SEP}\n"
        f"Цена: <b>{fmt(car['price'])}$</b>\nБонус: <b>+{round(car['bonus'] * 100)}%</b> к шансу любого дела\n"
        f"Проезд по городу — бесплатно\n💵 Баланс: {fmt(user.money)}$"
    )
    await show(call, text, kb(*rows), photo=img)


@router.callback_query(F.data.startswith("sal:view:"))
async def sal_view(call: CallbackQuery, user):
    await ack(call)
    if user is None:
        return await need_start(call)
    if not _in_salon(user):
        return await _no_salon(call)
    key = call.data.split(":")[2]
    if key in _catalog(user):
        await _view(call, user, key)


@router.callback_query(F.data.startswith("sal:buy:"))
async def sal_buy(call: CallbackQuery, session, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    if not _in_salon(user):
        return await _no_salon(call)
    key = call.data.split(":")[2]
    ok, msg = await economy.buy_car(session, user, key)
    await ack(call, msg, alert=True)
    if key in CARS:
        await _view(call, user, key)


@router.callback_query(F.data == "sal:sell")
async def sal_sell(call: CallbackQuery, session, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    ok, msg = await economy.sell_car(session, user)
    await ack(call, msg, alert=True)
    await salon_menu(call, user)
