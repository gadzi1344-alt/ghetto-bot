# -*- coding: utf-8 -*-
"""Казино: слоты, рулетка, «Больше или меньше». Ставки — кнопками или своей суммой."""
import logging
import random

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.handlers.start import need_start
from bot.keyboards.menus import kb
from bot.services import economy, scenes
from bot.utils.game_data import (
    CARD_NAMES, CASINO_BETS, CASINO_DEFAULT_BET, CASINO_LOCATIONS, CASINO_MIN_BET, HL_RTP,
    ROULETTE_BETS, ROULETTE_RED, SLOT_NAMES, SLOT_PAIR_CHERRY, SLOT_THREE, SLOT_WEIGHTS,
)
from bot.utils.helpers import SEP, fmt
from bot.utils.ui import ack, show

log = logging.getLogger(__name__)
router = Router()

# Выбранная ставка и «раздача» карты (in-memory; после рестарта бота — ставка по умолчанию)
_bets: dict[int, int] = {}
_hl: dict[int, tuple[int, int]] = {}

GAMES = {"slots": "🎰 Слоты", "rl": "🎡 Рулетка", "hl": "🃏 Больше/меньше"}


class Bet(StatesGroup):
    amount = State()


def _max_bet(user) -> int | None:
    return CASINO_LOCATIONS.get(user.location)


def _bet(user) -> int:
    cap = _max_bet(user) or CASINO_DEFAULT_BET
    return max(CASINO_MIN_BET, min(_bets.get(user.tg_id, CASINO_DEFAULT_BET), cap))


def _card(n: int) -> str:
    return CARD_NAMES.get(n, str(n))


def _bet_rows(game: str, current: int) -> list[list[tuple[str, str]]]:
    def b(amount: int) -> tuple[str, str]:
        mark = "✅ " if amount == current else ""
        return f"{mark}{fmt(amount)}$", f"cas:bet:{game}:{amount}"
    return [[b(CASINO_BETS[0]), b(CASINO_BETS[1]), b(CASINO_BETS[2])],
            [b(CASINO_BETS[3]), b(CASINO_BETS[4]), ("✍️ Своя", f"cas:custom:{game}")]]


async def _gate(call_or_msg, user) -> bool:
    """Казино есть не везде. True — можно играть."""
    if user is None:
        await need_start(call_or_msg)
        return False
    if _max_bet(user) is None:
        await ack(call_or_msg, "🎰 Казино есть только в Центре и Элитном районе. Поезжай туда!", alert=True)
        return False
    return True


# ───────────────────────── Главное меню казино ─────────────────────────
@router.callback_query(F.data == "casino")
async def casino_menu(call: CallbackQuery, state: FSMContext, user):
    await state.clear()
    await ack(call)
    if not await _gate(call, user):
        return
    _hl.pop(user.tg_id, None)
    text = (
        f"🎰 <b>Казино</b>\n{SEP}\n"
        f"🎰 <b>Слоты</b> — три в ряд, до ×{max(SLOT_THREE.values())}\n"
        f"🎡 <b>Рулетка</b> — красное/чёрное, числа, дюжины, зеро ×36\n"
        f"🃏 <b>Больше или меньше</b> — угадай следующую карту\n{SEP}\n"
        f"💵 Баланс: <b>{fmt(user.money)}$</b> · макс. ставка {fmt(_max_bet(user))}$\n"
        f"<i>Дом всегда в плюсе. Играй осторожно 😉</i>"
    )
    img = await scenes.render_scene("casino", "КАЗИНО", "Фортуна любит смелых")
    await show(call, text, kb(
        [("🎰 Слоты", "cas:slots"), ("🎡 Рулетка", "cas:rl")],
        [("🃏 Больше или меньше", "cas:hl")],
        [("🌆 Город", "city"), ("🏠 Меню", "menu")],
    ), photo=img)


# ───────────────────────── Экраны игр (выбор ставки) ─────────────────────────
async def _game_screen(target, user, game: str) -> None:
    bet = _bet(user)
    head = f"{GAMES[game]}\n{SEP}\n💰 Ставка: <b>{fmt(bet)}$</b> · Баланс: {fmt(user.money)}$\n"
    rows = _bet_rows(game, bet)
    if game == "slots":
        pays = " · ".join(f"{SLOT_NAMES[k]} ×{v}" for k, v in list(SLOT_THREE.items())[:3])
        text = (head + f"Три одинаковых символа — выигрыш. Две вишни — ×{SLOT_PAIR_CHERRY}.\n"
                f"<i>Выплаты: {pays} … семёрки ×{SLOT_THREE['seven']}!</i>")
        rows = [[(f"🎰 КРУТИТЬ — {fmt(bet)}$", "cas:slots:go")]] + rows
        scene = ("slots", "СЛОТЫ", "Три в ряд — выигрыш")
    elif game == "rl":
        text = head + "Выбери, на что ставишь 👇 (ставка списывается сразу)"
        types = list(ROULETTE_BETS.items())
        grid = [(f"{name} ×{mult}", f"cas:rl:go:{k}") for k, (name, mult) in types]
        rows = [grid[i:i + 2] for i in range(0, len(grid), 2)] + rows
        scene = ("roulette", "РУЛЕТКА", "Красное или чёрное?")
    else:
        text = head + ("Я открою карту — ты угадываешь, следующая будет <b>больше</b> или <b>меньше</b>.\n"
                       "Чем меньше шанс, тем выше множитель. Одинаковые карты — проигрыш.")
        rows = [[(f"🃏 Раздать карту — {fmt(bet)}$", "cas:hl:deal")]] + rows
        scene = ("hl", "БОЛЬШЕ ИЛИ МЕНЬШЕ", "Угадай следующую карту")
    rows.append([("◀️ Казино", "casino")])
    await show(target, text, kb(*rows), photo=await scenes.render_scene(*scene))


@router.callback_query(F.data.in_({"cas:slots", "cas:rl", "cas:hl"}))
async def game_open(call: CallbackQuery, state: FSMContext, user):
    await state.clear()
    await ack(call)
    if not await _gate(call, user):
        return
    _hl.pop(user.tg_id, None)
    await _game_screen(call, user, call.data.split(":")[1])


@router.callback_query(F.data.startswith("cas:bet:"))
async def set_bet(call: CallbackQuery, user):
    if not await _gate(call, user):
        return
    _, _, game, amount = call.data.split(":")
    if game not in GAMES or not amount.isdigit():
        return await ack(call)
    cap = _max_bet(user)
    _bets[user.tg_id] = min(int(amount), cap)
    await ack(call, f"Ставка: {fmt(_bets[user.tg_id])}$")
    _hl.pop(user.tg_id, None)
    await _game_screen(call, user, game)


# ───────────────────────── Своя ставка ─────────────────────────
@router.callback_query(F.data.startswith("cas:custom:"))
async def custom_bet(call: CallbackQuery, state: FSMContext, user):
    if not await _gate(call, user):
        return
    game = call.data.split(":")[2]
    if game not in GAMES:
        return await ack(call)
    await ack(call)
    await state.set_state(Bet.amount)
    await state.update_data(game=game)
    await show(
        call,
        f"✍️ <b>Своя ставка</b>\n{SEP}\nНапиши сумму от {CASINO_MIN_BET}$ до {fmt(_max_bet(user))}$.",
        kb([("◀️ Отмена", f"cas:{game}")]),
        photo=await scenes.render_scene("casino", "СВОЯ СТАВКА", "Фортуна любит смелых"),
    )


@router.message(Bet.amount, F.text, ~F.text.startswith("/"))
async def custom_bet_value(message: Message, state: FSMContext, user):
    if user is None or _max_bet(user) is None:
        await state.clear()
        return await need_start(message)
    raw = message.text.replace(" ", "").replace("$", "")
    if not raw.isdigit():
        return await message.answer("⚠️ Напиши число, например <code>2500</code>")
    amount, cap = int(raw), _max_bet(user)
    if not CASINO_MIN_BET <= amount <= cap:
        return await message.answer(f"⚠️ Ставка от {CASINO_MIN_BET}$ до {fmt(cap)}$")
    game = (await state.get_data()).get("game", "slots")
    await state.clear()
    _bets[user.tg_id] = amount
    await _game_screen(message, user, game)


# ───────────────────────── Слоты ─────────────────────────
def spin_slots() -> tuple[list[str], int]:
    """Крутим три барабана. Возвращает (символы, множитель выплаты)."""
    reels = random.choices(list(SLOT_WEIGHTS), weights=list(SLOT_WEIGHTS.values()), k=3)
    if reels[0] == reels[1] == reels[2]:
        return reels, SLOT_THREE[reels[0]]
    if reels.count("cherry") == 2:
        return reels, SLOT_PAIR_CHERRY
    return reels, 0


async def _check_bet(call: CallbackQuery, user, bet: int) -> bool:
    if user.money < bet:
        await ack(call, f"Не хватает {fmt(bet - user.money)}$ на ставку", alert=True)
        return False
    return True


@router.callback_query(F.data == "cas:slots:go")
async def slots_go(call: CallbackQuery, session, user):
    if not await _gate(call, user):
        return
    bet = _bet(user)
    if not await _check_bet(call, user, bet):
        return
    await ack(call)
    reels, mult = spin_slots()
    payout = bet * mult
    await economy.change_money(session, user, payout - bet, "casino_slots", "-".join(reels))
    if mult:
        title = "ДЖЕКПОТ!" if mult >= 36 else "ВЫИГРЫШ!"
        lines = [f"Выплата ×{mult}", f"+{fmt(payout - bet)}$ чистыми"]
        cap = f"🎰 <b>{title}</b> ×{mult}\n💰 Ставка {fmt(bet)}$ → выплата <b>{fmt(payout)}$</b>"
    else:
        title = "НЕ ПОВЕЗЛО"
        lines = [f"Ставка: {fmt(bet)}$", "Попробуй ещё раз"]
        cap = f"🎰 <b>Мимо...</b>\n💸 Потеряно: <b>{fmt(bet)}$</b>"
    img = await scenes.render_slots(reels, title, lines, bool(mult))
    cap += f"\n💵 Баланс: <b>{fmt(user.money)}$</b>"
    await show(call, cap, kb([(f"🎰 Ещё раз — {fmt(bet)}$", "cas:slots:go")], [("💰 Ставка", "cas:slots"), ("◀️ Казино", "casino")]), photo=img)


# ───────────────────────── Рулетка ─────────────────────────
def roulette_wins(kind: str, n: int) -> bool:
    if kind == "zero":
        return n == 0
    if n == 0:
        return False
    return {
        "red": n in ROULETTE_RED, "black": n not in ROULETTE_RED,
        "even": n % 2 == 0, "odd": n % 2 == 1,
        "low": n <= 18, "high": n >= 19,
        "d1": n <= 12, "d2": 13 <= n <= 24, "d3": n >= 25,
    }[kind]


@router.callback_query(F.data.startswith("cas:rl:go:"))
async def roulette_go(call: CallbackQuery, session, user):
    if not await _gate(call, user):
        return
    kind = call.data.split(":")[3]
    if kind not in ROULETTE_BETS:
        return await ack(call)
    bet = _bet(user)
    if not await _check_bet(call, user, bet):
        return
    await ack(call)
    name, mult = ROULETTE_BETS[kind]
    number = random.randint(0, 36)
    win = roulette_wins(kind, number)
    payout = bet * mult if win else 0
    await economy.change_money(session, user, payout - bet, "casino_roulette", f"{kind}:{number}")
    if win:
        title, lines = "ВЫИГРЫШ!", [f"Ставка: {name}", f"+{fmt(payout - bet)}$"]
        cap = f"🎡 Выпало <b>{number}</b> — <b>выигрыш!</b>\n✅ {name} ×{mult}: выплата <b>{fmt(payout)}$</b>"
    else:
        title, lines = "ПРОИГРЫШ", [f"Ставка: {name}", f"-{fmt(bet)}$"]
        cap = f"🎡 Выпало <b>{number}</b> — мимо.\n💸 Ставка {name}: потеряно <b>{fmt(bet)}$</b>"
    img = await scenes.render_roulette(number, title, lines, win)
    cap += f"\n💵 Баланс: <b>{fmt(user.money)}$</b>"
    await show(call, cap, kb([(f"🔁 Повторить: {name}", f"cas:rl:go:{kind}")], [("🎡 Другая ставка", "cas:rl"), ("◀️ Казино", "casino")]), photo=img)


# ───────────────────────── Больше или меньше ─────────────────────────
def hl_multipliers(card: int) -> tuple[float, float]:
    """Множители для «больше» и «меньше» (0 — вариант невозможен)."""
    up = HL_RTP * 13 / (13 - card) if card < 13 else 0.0
    down = HL_RTP * 13 / (card - 1) if card > 1 else 0.0
    return up, down


@router.callback_query(F.data == "cas:hl:deal")
async def hl_deal(call: CallbackQuery, user):
    if not await _gate(call, user):
        return
    bet = _bet(user)
    if not await _check_bet(call, user, bet):
        return
    await ack(call)
    card = random.randint(1, 13)
    _hl[user.tg_id] = (bet, card)
    up, down = hl_multipliers(card)
    row = []
    if up:
        row.append((f"🔼 Больше ×{up:.2f}", "cas:hl:pick:h"))
    if down:
        row.append((f"🔽 Меньше ×{down:.2f}", "cas:hl:pick:l"))
    img = await scenes.render_cards(card, None, "БОЛЬШЕ ИЛИ МЕНЬШЕ", [f"Ставка {fmt(bet)}$", "Следующая карта больше или меньше?"])
    text = f"🃏 <b>Карта: {_card(card)}</b>\n💰 Ставка: {fmt(bet)}$\nСледующая карта будет больше или меньше? (одинаковая — проигрыш)"
    await show(call, text, kb(row, [("❌ Отмена", "cas:hl")]), photo=img)


@router.callback_query(F.data.startswith("cas:hl:pick:"))
async def hl_pick(call: CallbackQuery, session, user):
    if not await _gate(call, user):
        return
    deal = _hl.pop(user.tg_id, None)
    if deal is None:
        await ack(call, "Раздача устарела — сыграй заново", alert=True)
        return await _game_screen(call, user, "hl")
    bet, card = deal
    if not await _check_bet(call, user, bet):
        return
    await ack(call)
    choice = call.data.split(":")[3]
    up, down = hl_multipliers(card)
    mult = up if choice == "h" else down
    nxt = random.randint(1, 13)
    win = bool(mult) and ((nxt > card) if choice == "h" else (nxt < card))
    payout = int(bet * mult) if win else 0
    await economy.change_money(session, user, payout - bet, "casino_hl", f"{card}->{nxt} {choice}")
    guess = "больше" if choice == "h" else "меньше"
    if win:
        title, state = "УГАДАЛ!", "win"
        lines = [f"Ты сказал «{guess}»", f"+{fmt(payout - bet)}$ (×{mult:.2f})"]
        cap = f"🃏 {_card(card)} → <b>{_card(nxt)}</b> — угадал «{guess}»!\n✅ Выплата <b>{fmt(payout)}$</b> (×{mult:.2f})"
    else:
        title, state = "МИМО", "lose"
        tie = " Одинаковые карты — проигрыш." if nxt == card else ""
        lines = [f"Ты сказал «{guess}»", f"-{fmt(bet)}$"]
        cap = f"🃏 {_card(card)} → <b>{_card(nxt)}</b> — не угадал.{tie}\n💸 Потеряно <b>{fmt(bet)}$</b>"
    img = await scenes.render_cards(card, nxt, title, lines, state)
    cap += f"\n💵 Баланс: <b>{fmt(user.money)}$</b>"
    await show(call, cap, kb([(f"🃏 Новая раздача — {fmt(bet)}$", "cas:hl:deal")], [("💰 Ставка", "cas:hl"), ("◀️ Казино", "casino")]), photo=img)
