# -*- coding: utf-8 -*-
from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot.handlers.city import job_for_location
from bot.handlers.start import need_start
from bot.keyboards.menus import kb
from bot.services import economy
from bot.services.scenes import render_scene
from bot.utils.game_data import JOBS
from bot.utils.helpers import SEP, fmt, fmt_secs
from bot.utils.ui import ack, show

router = Router()


async def _screen(call: CallbackQuery, user) -> None:
    state, left = economy.job_status(user)
    if user.job_type in JOBS:
        key, job = user.job_type, JOBS[user.job_type]       # идёт смена (возможно, начатая в другом районе)
    else:
        found = job_for_location(user.location)
        if not found:
            await show(call, f"💼 <b>Работа</b>\n{SEP}\nВ этом районе работы нет. Поищи в других районах на карте города.",
                       kb([("🌆 Город", "city")]), photo=await render_scene("jobs", "РАБОТА", "Тут пока нечего делать"))
            return
        key, job = found

    pay_lo, pay_hi = job["pay"]
    head = f"{job['emoji']} <b>{job['name']}</b>\n{SEP}\n"
    info = f"⏱ Смена: <b>{job['minutes']} мин</b>\n💵 Зарплата: <b>{fmt(pay_lo)}–{fmt(pay_hi)}$</b>\n✨ Опыт: +{job['xp']} XP\n"
    if state == "working":
        text = head + info + f"\n🔨 Ты на смене. Осталось: <b>{fmt_secs(left)}</b>"
        rows = [[("🔄 Обновить", "jobs")], [("🌆 Город", "city")]]
    elif state == "done":
        text = head + info + "\n✅ <b>Смена закончена!</b> Забирай деньги."
        rows = [[("💰 Забрать зарплату", "jobs:collect")], [("🌆 Город", "city")]]
    else:
        lvl_note = "" if user.level >= job["min_level"] else f"\n🔒 Нужен {job['min_level']} уровень"
        text = head + info + f"\n<i>Честный заработок — без тюрьмы и риска. Пока работаешь, дела проворачивать нельзя.</i>{lvl_note}"
        rows = [[("🔨 Начать смену", f"jobs:start:{key}")], [("🌆 Город", "city")]]
    img = await render_scene("jobs", job["name"].upper(), "Честный заработок")
    await show(call, text, kb(*rows), photo=img)


@router.callback_query(F.data == "jobs")
async def jobs_menu(call: CallbackQuery, user):
    await ack(call)
    if user is None:
        return await need_start(call)
    await _screen(call, user)


@router.callback_query(F.data.startswith("jobs:start:"))
async def jobs_start(call: CallbackQuery, session, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    ok, msg = await economy.start_job(session, user, call.data.split(":")[2])
    await ack(call, msg, alert=True)
    await _screen(call, user)


@router.callback_query(F.data == "jobs:collect")
async def jobs_collect(call: CallbackQuery, session, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    ok, info, pay = await economy.finish_job(session, user)
    if ok:
        extra = f"\n🎉 Новый уровень: {user.level}!" if info == "levelup" else ""
        await ack(call, f"💰 Зарплата: +{fmt(pay)}$", alert=True)
        await show(
            call,
            f"💰 <b>Смена окончена</b>\n{SEP}\nЗарплата: <b>+{fmt(pay)}$</b>{extra}\n💵 Баланс: {fmt(user.money)}$",
            kb([("🔨 Ещё смену", "jobs"), ("🌆 Город", "city")], [("🏠 Меню", "menu")]),
            photo=await render_scene("jobs", "ЗАРПЛАТА", "Честный заработок"),
        )
    else:
        await ack(call, info, alert=True)
        await _screen(call, user)
