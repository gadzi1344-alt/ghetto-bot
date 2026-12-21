# -*- coding: utf-8 -*-
"""Город: карта, передвижение между районами и места в районе (работа, казино, автосалон)."""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.handlers.start import need_start
from bot.keyboards.menus import kb
from bot.services import economy, scenes
from bot.utils.game_data import CARS, JOBS, LOCATIONS, PLACES
from bot.utils.helpers import SEP, fmt, fmt_secs
from bot.utils.ui import ack, show

router = Router()

PLACE_LABELS = {"casino": ("🎰 Казино", "casino"), "salon": ("🚗 Автосалон", "salon")}


def job_for_location(key: str):
    """Работа, которая есть в этом районе: (ключ, описание) или None."""
    return next(((k, j) for k, j in JOBS.items() if j["location"] == key), None)


@router.message(Command("city"))
@router.callback_query(F.data == "city")
async def city_menu(event: Message | CallbackQuery, state: FSMContext, user):
    await state.clear()
    await ack(event)
    if user is None:
        return await need_start(event)

    loc = LOCATIONS[user.location]
    places = PLACES.get(user.location, [])
    place_rows: list[tuple[str, str]] = []
    names = []
    job = job_for_location(user.location)
    if "jobs" in places and job:
        place_rows.append((f"{job[1]['emoji']} {job[1]['name']}", "jobs"))
        names.append(f"{job[1]['emoji']} {job[1]['name']} (ур. {job[1]['min_level']}+)")
    for p in places:
        if p in PLACE_LABELS:
            place_rows.append(PLACE_LABELS[p])
            names.append(PLACE_LABELS[p][0])

    rows: list[list[tuple[str, str]]] = []
    for i in range(0, len(place_rows), 2):
        rows.append(place_rows[i:i + 2])
    # Куда поехать
    moves = []
    for key, other in LOCATIONS.items():
        if key == user.location:
            continue
        fare = economy.travel_fare(user, key)
        label = f"{other['emoji']} {other['name']} — " + ("🚗 бесплатно" if user.car in CARS and other["cost"] else (f"{fmt(fare)}$" if fare else "бесплатно"))
        moves.append((label, f"city:go:{key}"))
    for i in range(0, len(moves), 2):
        rows.append(moves[i:i + 2])
    rows.append([("🏠 Меню", "menu")])

    state_job, left = economy.job_status(user)
    job_line = ""
    if state_job == "working":
        job_line = f"\n💼 На смене: ещё {fmt_secs(left)}"
    elif state_job == "done":
        job_line = "\n💼 <b>Смена закончена — забери зарплату в разделе «Работа»!</b>"
    car_line = f"🚗 {CARS[user.car]['name']} — проезд бесплатный" if user.car in CARS else "🚶 Без машины: проезд платный (купи тачку в автосалоне)"
    text = (
        f"🌆 <b>Город</b>\n{SEP}\n"
        f"📍 Ты в районе: {loc['emoji']} <b>{loc['name']}</b>\n"
        f"<i>{loc['desc']}</i>\n"
        f"Награды ×{loc['reward']} · шанс {loc['success'] * 100:+.0f}%\n\n"
        f"<b>Здесь есть:</b> {', '.join(names) if names else 'пока ничего интересного'}\n"
        f"{car_line}{job_line}\n{SEP}\n"
        f"<i>Куда отправимся? 👇</i>"
    )
    img = await scenes.render_city_map(user.location, user.level)
    await show(event, text, kb(*rows), photo=img)


@router.callback_query(F.data.startswith("city:go:"))
async def city_go(call: CallbackQuery, session, state: FSMContext, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    key = call.data.split(":")[2]
    loc = LOCATIONS.get(key)
    if not loc or key == user.location:
        return await ack(call)
    if economy.jail_left(user):
        return await ack(call, "🔒 Из тюрьмы никуда не уедешь", alert=True)
    if economy.job_status(user)[0] == "working":
        return await ack(call, "💼 Ты на смене — с работы не уйдёшь", alert=True)
    if user.level < loc["min_level"]:
        return await ack(call, f"🔒 В этот район пускают с {loc['min_level']} уровня", alert=True)
    fare = economy.travel_fare(user, key)
    if user.money < fare:
        return await ack(call, f"Не хватает {fmt(fare - user.money)}$ на дорогу", alert=True)
    if fare:
        await economy.change_money(session, user, -fare, "travel", loc["name"])
    user.location = key
    how = "на своей тачке" if user.car in CARS else ("пешком" if not fare else "на такси")
    await ack(call, f"Ты приехал {how}: {loc['name']}")
    await city_menu(call, state, user)
