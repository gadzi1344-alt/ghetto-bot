# -*- coding: utf-8 -*-
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.handlers.start import need_start
from bot.keyboards.menus import kb
from bot.services import economy, image_gen
from bot.services.scenes import render_scene
from bot.utils.game_data import BUSINESSES, LEVEL_INCOME
from bot.utils.helpers import SEP, fmt
from bot.utils.ui import ack, show

router = Router()


@router.message(Command("business"))
@router.callback_query(F.data == "biz")
async def biz_list(event: Message | CallbackQuery, session, user):
    await ack(event)
    if user is None:
        return await need_start(event)
    owned = {b.type: b for b in await economy.get_businesses(session, user.id)}
    pending = sum(economy.pending_income(b) for b in owned.values())

    lines = []
    rows = []
    for key, cfg in BUSINESSES.items():
        b = owned.get(key)
        if b:
            lines.append(f"{cfg['emoji']} <b>{cfg['name']}</b> · ур.{b.level} · +{fmt(economy.income_per_hour(key, b.level))}$/ч")
            rows.append([(f"{cfg['emoji']} {cfg['name']} ✅ ур.{b.level}", f"biz:view:{key}")])
        else:
            lines.append(f"{cfg['emoji']} {cfg['name']} — {fmt(cfg['price'])}$ (+{fmt(economy.income_per_hour(key, 1))}$/ч)")
            rows.append([(f"{cfg['emoji']} {cfg['name']} — {fmt(cfg['price'])}$", f"biz:view:{key}")])
    if owned:
        rows.append([(f"💰 Собрать доход ({fmt(pending)}$)", "biz:collect")])
    rows.append([("🏠 Меню", "menu")])

    text = (
        f"🏢 <b>Бизнесы</b>\n{SEP}\n" + "\n".join(lines) +
        f"\n{SEP}\n💵 Баланс: <b>{fmt(user.money)}$</b>\n"
        f"<i>Доход начисляется каждый час автоматически. У каждого бизнеса 3 уровня: ×1, ×2, ×3.</i>"
    )
    img = await render_scene("biz", "БИЗНЕСЫ", "Деньги должны работать")
    await show(event, text, kb(*rows), photo=img)


async def _view(call: CallbackQuery, session, user, key: str) -> None:
    cfg = BUSINESSES[key]
    biz = next((b for b in await economy.get_businesses(session, user.id) if b.type == key), None)
    rows: list[list[tuple[str, str]]] = []
    if biz is None:
        income = economy.income_per_hour(key, 1)
        status = f"Цена: {fmt(cfg['price'])}$"
        rows.append([(f"🛒 Купить за {fmt(cfg['price'])}$", f"biz:buy:{key}")])
        level, owned = 1, False
    elif biz.level < 3:
        income, level, owned = economy.income_per_hour(key, biz.level), biz.level, True
        price = economy.upgrade_price(key, biz.level + 1)
        nxt = economy.income_per_hour(key, biz.level + 1)
        status = f"До ур.{biz.level + 1}: {fmt(price)}$ → +{fmt(nxt)}$/ч"
        rows.append([(f"⬆️ Улучшить за {fmt(price)}$", f"biz:up:{key}")])
    else:
        income, level, owned = economy.income_per_hour(key, 3), 3, True
        status = "МАКСИМАЛЬНЫЙ УРОВЕНЬ"
    rows.append([("◀️ К бизнесам", "biz")])

    img = await image_gen.render_business(cfg["name"], level, income, status, cfg["accent"], owned)
    caption = (
        f"{cfg['emoji']} <b>{cfg['name']}</b>\n{SEP}\n"
        f"Доход: <b>{fmt(income)}$/час</b> (ур.{level}: ×{LEVEL_INCOME[level]})\n"
        f"💵 Баланс: {fmt(user.money)}$"
    )
    await show(call, caption, kb(*rows), photo=img)


@router.callback_query(F.data.startswith("biz:view:"))
async def biz_view(call: CallbackQuery, session, user):
    await ack(call)
    if user is None:
        return await need_start(call)
    key = call.data.split(":")[2]
    if key in BUSINESSES:
        await _view(call, session, user, key)


@router.callback_query(F.data.startswith("biz:buy:") | F.data.startswith("biz:up:"))
async def biz_action(call: CallbackQuery, session, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    _, action, key = call.data.split(":")
    if key not in BUSINESSES:
        return await ack(call)
    func = economy.buy_business if action == "buy" else economy.upgrade_business
    ok, msg = await func(session, user, key)
    await ack(call, msg, alert=True)
    await _view(call, session, user, key)


@router.callback_query(F.data == "biz:collect")
async def biz_collect(call: CallbackQuery, session, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    total = await economy.collect_user(session, user)
    await ack(call, f"💰 Собрано: +{fmt(total)}$" if total else "Пока нечего собирать — подожди немного", alert=True)
    await biz_list(call, session, user)
