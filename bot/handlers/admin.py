# -*- coding: utf-8 -*-
import asyncio
import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import func, select

from bot.config import ADMIN_IDS
from bot.database.models import AdminLog, Business, Transaction, User
from bot.keyboards.menus import kb
from bot.services import economy
from bot.services.scenes import render_scene
from bot.utils.game_data import BUSINESSES, MAX_HP
from bot.utils.helpers import SEP, fmt
from bot.utils.ui import ack, show

log = logging.getLogger(__name__)
router = Router()
# Весь роутер доступен только админам из ADMIN_IDS
router.message.filter(F.from_user.id.in_(ADMIN_IDS))
router.callback_query.filter(F.from_user.id.in_(ADMIN_IDS))


class Adm(StatesGroup):
    money = State()
    hp = State()
    ban = State()
    unban = State()
    mult = State()
    broadcast = State()


CANCEL = kb([("◀️ Отмена", "adm")])


async def a_show(target, text, markup=None) -> None:
    """Любой экран админки — с картинкой."""
    img = await render_scene("admin", "АДМИН-ПАНЕЛЬ", "Власть — это ответственность")
    await show(target, text, markup, photo=img)


def admin_menu():
    return kb(
        [("💰 Выдать деньги", "adm:money"), ("❤️ Выдать HP", "adm:hp")],
        [("🚫 Забанить", "adm:ban"), ("✅ Разбанить", "adm:unban")],
        [("🏢 Баланс бизнеса", "adm:biz"), ("📢 Рассылка", "adm:bc")],
        [("📊 Статистика", "adm:stats"), ("📜 Логи", "adm:logs")],
        [("🏠 Меню", "menu")],
    )


@router.message(Command("admin"))
@router.callback_query(F.data == "adm")
async def admin_panel(event: Message | CallbackQuery, state: FSMContext):
    await state.clear()
    await ack(event)
    await a_show(event, f"👮 <b>Админ-панель</b>\n{SEP}\nВыбери действие:", admin_menu())


# ───────────────────────── Запросы ввода ─────────────────────────
PROMPTS = {
    "money": (Adm.money, "💰 <b>Выдать деньги</b>\nНапиши: <code>ник сумма</code>\nНапример: <code>Vasya 5000</code> (минус — забрать)"),
    "hp": (Adm.hp, "❤️ <b>Выдать HP</b>\nНапиши: <code>ник число</code>\nНапример: <code>Vasya 50</code>"),
    "ban": (Adm.ban, "🚫 <b>Бан</b>\nНапиши ник или Telegram ID игрока:"),
    "unban": (Adm.unban, "✅ <b>Разбан</b>\nНапиши ник или Telegram ID игрока:"),
    "bc": (Adm.broadcast, "📢 <b>Рассылка</b>\nОтправь текст сообщения — он уйдёт всем игрокам (можно с форматированием)."),
}


@router.callback_query(F.data.in_({f"adm:{k}" for k in PROMPTS}))
async def ask_input(call: CallbackQuery, state: FSMContext):
    await ack(call)
    st, text = PROMPTS[call.data.split(":")[1]]
    await state.set_state(st)
    await a_show(call, text, CANCEL)


async def _parse_target_amount(message: Message, session):
    """'ник число' -> (user, число) или (None, None) с ответом об ошибке."""
    parts = message.text.strip().rsplit(maxsplit=1)
    if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
        await a_show(message, "⚠️ Формат: <code>ник число</code>", CANCEL)
        return None, None
    target = await economy.find_target(session, parts[0])
    if target is None:
        await a_show(message, "🤷 Игрок не найден. Попробуй ещё раз:", CANCEL)
        return None, None
    return target, int(parts[1])


@router.message(Adm.money, F.text, ~F.text.startswith("/"))
async def do_money(message: Message, state: FSMContext, session):
    target, amount = await _parse_target_amount(message, session)
    if target is None:
        return
    actual = await economy.change_money(session, target, amount, "admin", f"admin {message.from_user.id}")
    await economy.log_admin(session, message.from_user.id, "money", target.tg_id, f"{amount:+d} (факт {actual:+d})")
    await state.clear()
    await a_show(message, f"✅ {target.nickname}: {actual:+d}$ → теперь {fmt(target.money)}$", admin_menu())


@router.message(Adm.hp, F.text, ~F.text.startswith("/"))
async def do_hp(message: Message, state: FSMContext, session):
    target, amount = await _parse_target_amount(message, session)
    if target is None:
        return
    target.hp = max(1, min(MAX_HP, target.hp + amount))
    target.last_hp_update = economy.now()
    await economy.log_admin(session, message.from_user.id, "hp", target.tg_id, f"{amount:+d}")
    await state.clear()
    await a_show(message, f"✅ {target.nickname}: HP теперь {target.hp}/{MAX_HP}", admin_menu())


@router.message(Adm.ban, F.text, ~F.text.startswith("/"))
async def do_ban(message: Message, state: FSMContext, session):
    target = await economy.find_target(session, message.text)
    if target is None:
        return await a_show(message, "🤷 Игрок не найден. Попробуй ещё раз:", CANCEL)
    if target.tg_id in ADMIN_IDS:
        return await a_show(message, "⛔ Админа банить нельзя.", CANCEL)
    target.is_banned = True
    await economy.log_admin(session, message.from_user.id, "ban", target.tg_id, target.nickname)
    await state.clear()
    await a_show(message, f"🚫 {target.nickname} забанен.", admin_menu())


@router.message(Adm.unban, F.text, ~F.text.startswith("/"))
async def do_unban(message: Message, state: FSMContext, session):
    target = await economy.find_target(session, message.text)
    if target is None:
        return await a_show(message, "🤷 Игрок не найден. Попробуй ещё раз:", CANCEL)
    target.is_banned = False
    await economy.log_admin(session, message.from_user.id, "unban", target.tg_id, target.nickname)
    await state.clear()
    await a_show(message, f"✅ {target.nickname} разбанен.", admin_menu())
    try:
        await message.bot.send_message(target.tg_id, "✅ Тебя разбанили. С возвращением!")
    except Exception:
        pass


# ───────────────────────── Глобальный баланс бизнеса ─────────────────────────
@router.callback_query(F.data == "adm:biz")
async def biz_choose(call: CallbackQuery):
    await ack(call)
    rows = [[(f"{c['emoji']} {c['name']} (×{economy.GLOBAL_MULT.get(k, 1.0):g})", f"adm:mult:{k}")] for k, c in BUSINESSES.items()]
    rows.append([("◀️ Назад", "adm")])
    await a_show(call, f"🏢 <b>Баланс бизнеса</b>\n{SEP}\nВыбери бизнес — изменится множитель дохода для ВСЕХ игроков.", kb(*rows))


@router.callback_query(F.data.startswith("adm:mult:"))
async def mult_ask(call: CallbackQuery, state: FSMContext):
    await ack(call)
    key = call.data.split(":")[2]
    if key not in BUSINESSES:
        return
    await state.set_state(Adm.mult)
    await state.update_data(btype=key)
    cfg = BUSINESSES[key]
    await a_show(
        call,
        f"{cfg['emoji']} <b>{cfg['name']}</b>\nТекущий множитель дохода: <b>×{economy.GLOBAL_MULT.get(key, 1.0):g}</b>\n\n"
        f"Напиши новый множитель (от 0.1 до 20), например <code>1.5</code>. <code>1</code> — вернуть как было.",
        CANCEL,
    )


@router.message(Adm.mult, F.text, ~F.text.startswith("/"))
async def mult_set(message: Message, state: FSMContext, session):
    try:
        value = float(message.text.replace(",", ".").strip())
    except ValueError:
        return await a_show(message, "⚠️ Нужно число, например <code>1.5</code>", CANCEL)
    if not 0.1 <= value <= 20:
        return await a_show(message, "⚠️ Допустимо от 0.1 до 20", CANCEL)
    key = (await state.get_data()).get("btype")
    if key not in BUSINESSES:
        await state.clear()
        return await a_show(message, "Что-то пошло не так, начни заново.", admin_menu())
    # Сначала выплачиваем накопленное по старой ставке — чтобы смена множителя не переписала прошлое
    await economy.pay_all_income(session)
    await economy.set_income_mult(session, key, value)
    await economy.log_admin(session, message.from_user.id, "biz_mult", None, f"{key} ×{value:g}")
    await state.clear()
    await a_show(message, f"✅ {BUSINESSES[key]['name']}: множитель дохода ×{value:g} для всех игроков.", admin_menu())


# ───────────────────────── Рассылка ─────────────────────────
@router.message(Adm.broadcast, F.text, ~F.text.startswith("/"))
async def bc_preview(message: Message, state: FSMContext):
    await state.update_data(text=message.html_text)
    await a_show(
        message,
        f"📢 <b>Предпросмотр рассылки:</b>\n{SEP}\n{message.html_text}\n{SEP}\nОтправить всем игрокам?",
        kb([("✅ Отправить", "adm:bc_go"), ("❌ Отмена", "adm")]),
    )


@router.callback_query(F.data == "adm:bc_go", Adm.broadcast)
async def bc_send(call: CallbackQuery, state: FSMContext, session):
    text = (await state.get_data()).get("text")
    await state.clear()
    if not text:
        return await ack(call, "Нет текста", alert=True)
    await ack(call, "Отправляю...")
    ids = list(await session.scalars(select(User.tg_id).where(User.is_banned.is_(False))))
    await economy.log_admin(session, call.from_user.id, "broadcast", None, f"{len(ids)} получателей: {text[:80]}")
    await session.commit()  # закрываем запись до долгой рассылки

    ok = fail = 0
    for tg_id in ids:
        try:
            await call.bot.send_message(tg_id, f"📢 <b>Объявление</b>\n{SEP}\n{text}")
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)  # не упираемся в лимиты Telegram
    await a_show(call, f"📢 Рассылка завершена.\n✅ Доставлено: {ok}\n❌ Не доставлено: {fail}", admin_menu())


# ───────────────────────── Статистика и логи ─────────────────────────
@router.callback_query(F.data == "adm:stats")
async def stats(call: CallbackQuery, session):
    await ack(call)
    players = await session.scalar(select(func.count(User.id))) or 0
    banned = await session.scalar(select(func.count(User.id)).where(User.is_banned.is_(True))) or 0
    money = await session.scalar(select(func.coalesce(func.sum(User.money), 0))) or 0
    bizs = await session.scalar(select(func.count(Business.id))) or 0
    txs = await session.scalar(select(func.count(Transaction.id))) or 0
    jailed = sum(1 for u in await session.scalars(select(User)) if economy.jail_left(u))
    text = (
        f"📊 <b>Статистика</b>\n{SEP}\n"
        f"👥 Игроков: <b>{players}</b> (забанено: {banned})\n"
        f"💵 Денег в экономике: <b>{fmt(money)}$</b>\n"
        f"📈 В среднем на игрока: {fmt(money / players) if players else 0}$\n"
        f"🏢 Бизнесов: {bizs}\n🔒 Сейчас в тюрьме: {jailed}\n🧾 Транзакций: {fmt(txs)}"
    )
    await a_show(call, text, kb([("◀️ Назад", "adm")]))


@router.callback_query(F.data == "adm:logs")
async def logs(call: CallbackQuery, session):
    await ack(call)
    admin_rows = list(await session.scalars(select(AdminLog).order_by(AdminLog.id.desc()).limit(6)))
    tx_rows = (await session.execute(
        select(Transaction, User.nickname).join(User, User.id == Transaction.user_id)
        .order_by(Transaction.id.desc()).limit(6)
    )).all()
    a = "\n".join(
        f"{r.created_at:%d.%m %H:%M} · {r.action} · {r.target_id or '—'} · {r.meta[:28]}" for r in admin_rows
    ) or "пока пусто"
    t = "\n".join(
        f"{tx.created_at:%H:%M} · {nick} · {tx.amount:+d}$ · {tx.type}" for tx, nick in tx_rows
    ) or "пока пусто"
    text = f"📜 <b>Логи</b>\n{SEP}\n<b>Действия админов:</b>\n<code>{a}</code>\n\n<b>Последние транзакции:</b>\n<code>{t}</code>"
    await a_show(call, text, kb([("◀️ Назад", "adm")]))
