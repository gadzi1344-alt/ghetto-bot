# -*- coding: utf-8 -*-
import logging
import time

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.handlers.start import need_start
from bot.keyboards.menus import kb
from bot.services import crime as crime_logic
from bot.services import economy, image_gen
from bot.services.scenes import render_scene
from bot.utils.game_data import BAIL_PER_MINUTE, CARS, CRIMES, FIGHT, LOCATIONS, MIN_HP_FOR_CRIME
from bot.utils.helpers import SEP, fmt, fmt_secs, hp_line
from bot.utils.ui import ack, show

log = logging.getLogger(__name__)
router = Router()

# Кулдауны преступлений (in-memory): (tg_id, kind) -> время, когда можно снова
_cooldowns: dict[tuple[int, str], float] = {}


class Fight(StatesGroup):
    target = State()


def _cd_left(tg_id: int, kind: str) -> int:
    left = _cooldowns.get((tg_id, kind), 0.0) - time.monotonic()
    return int(left) + 1 if left > 0 else 0


def _set_cd(tg_id: int, kind: str, seconds: int) -> None:
    _cooldowns[(tg_id, kind)] = time.monotonic() + seconds
    if len(_cooldowns) > 5000:
        now = time.monotonic()
        for k in [k for k, v in _cooldowns.items() if v < now]:
            _cooldowns.pop(k, None)


def bail_price(user) -> int:
    minutes = max(1, -(-economy.jail_left(user) // 60))
    return minutes * BAIL_PER_MINUTE


async def _jail_screen(target, user) -> None:
    left = economy.jail_left(user)
    text = (
        f"🔒 <b>Ты за решёткой</b>\n{SEP}\n"
        f"Осталось сидеть: <b>{fmt_secs(left)}</b>\n"
        f"Адвокат берёт: <b>{fmt(bail_price(user))}$</b>\n\n"
        f"<i>Пока ты в тюрьме, дела не провернуть.</i>"
    )
    img = await render_scene("jail", "ТЮРЬМА", "Сиди и думай о жизни")
    await show(target, text, kb([(f"💸 Откупиться ({fmt(bail_price(user))}$)", "crime:bail")], [("🏠 Меню", "menu")]), photo=img)


def _check_can_act(user, kind: str | None = None) -> str | None:
    """Возвращает текст ошибки, если игрок не может идти на дело."""
    if economy.jail_left(user):
        return "jail"
    job_state, job_left = economy.job_status(user)
    if job_state == "working":
        return f"💼 Ты на смене — ещё {fmt_secs(job_left)}. Сначала закончи работу."
    if user.hp < MIN_HP_FOR_CRIME:
        return f"❤️ Ты слишком слаб (HP {user.hp}). Загляни в больницу — нужно минимум {MIN_HP_FOR_CRIME} HP."
    if kind in CRIMES and user.level < CRIMES[kind]["min_level"]:
        return f"🔒 «{CRIMES[kind]['name']}» доступна с {CRIMES[kind]['min_level']} уровня."
    return None


@router.message(Command("crime"))
@router.callback_query(F.data == "crime")
async def crime_menu(event: Message | CallbackQuery, state: FSMContext, user):
    await state.clear()
    await ack(event)
    if user is None:
        return await need_start(event)
    await _show_crime_menu(event, user)


async def _show_crime_menu(event: Message | CallbackQuery, user) -> None:
    if economy.jail_left(user):
        return await _jail_screen(event, user)

    loc = LOCATIONS[user.location]
    lines = []
    for kind in ("rob", "car"):
        cfg = CRIMES[kind]
        lo, hi = crime_logic.reward_range(user, kind)
        lines.append(f"{cfg['emoji']} <b>{cfg['name']}</b> — шанс {round(crime_logic.solo_chance(user, kind) * 100)}%, +{fmt(lo)}–{fmt(hi)}$")
    lines.append(f"⚔️ <b>Разборка</b> — PvP по нику, забираешь {round(FIGHT['steal_pct'] * 100)}% денег соперника")
    m = CRIMES["murder"]
    lines.append(f"{m['emoji']} <b>Мокруха</b> — шанс {round(crime_logic.solo_chance(user, 'murder') * 100)}%, ур. {m['min_level']}+, ставка: всё имущество")

    car_line = f"\n🚗 {CARS[user.car]['name']}: +{round(CARS[user.car]['bonus'] * 100)}% к шансу" if user.car in CARS else ""
    text = (
        f"🔫 <b>Криминал</b>\n{SEP}\n"
        f"📍 {loc['emoji']} {loc['name']} · награды ×{loc['reward']}{car_line}\n"
        f"{hp_line(user.hp)}\n{SEP}\n" + "\n".join(lines) +
        f"\n{SEP}\n<i>Провал = штраф, потеря HP и тюрьма.</i>"
    )
    await show(event, text, kb(
        [("🔫 Ограбление", "crime:do:rob"), ("🚗 Угон", "crime:do:car")],
        [("⚔️ Разборка", "crime:fight"), ("💀 Мокруха", "crime:ask:murder")],
        [("🏠 Меню", "menu")],
    ), photo=await render_scene("crime", "КРИМИНАЛ", "Риск — благородное дело"))


async def _run_solo(call: CallbackQuery, session, user, kind: str) -> None:
    err = _check_can_act(user, kind)
    if err == "jail":
        await ack(call)
        return await _jail_screen(call, user)
    if err:
        return await ack(call, err, alert=True)
    left = _cd_left(user.tg_id, kind)
    if left:
        return await ack(call, f"⏳ Рано. Подожди ещё {left} с", alert=True)

    await ack(call)
    _set_cd(user.tg_id, kind, CRIMES[kind]["cd"])
    res = await crime_logic.run_solo(session, user, kind)
    img = await image_gen.render_crime(res.title, res.lines, res.success, res.bg)
    caption = res.caption + (f"\n\n🎉 <b>НОВЫЙ УРОВЕНЬ: {user.level}!</b>" if res.levelup else "")
    caption += f"\n\n💵 Баланс: {fmt(user.money)}$ · {hp_line(user.hp)}"
    if res.success:
        rows = [[("🔁 Ещё раз", f"crime:do:{kind}")], [("🔫 Криминал", "crime"), ("🏠 Меню", "menu")]]
    else:
        rows = [[("🔒 Тюрьма", "crime")], [("🏥 Больница", "hosp"), ("🏠 Меню", "menu")]]
    await show(call, caption, kb(*rows), photo=img)


@router.callback_query(F.data.startswith("crime:do:"))
async def crime_do(call: CallbackQuery, session, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    kind = call.data.split(":")[2]
    if kind not in CRIMES:
        return await ack(call)
    if kind == "murder":  # мокруха — только через подтверждение
        return await ack(call, "Сначала подтверди ставку", alert=True)
    await _run_solo(call, session, user, kind)


@router.callback_query(F.data == "crime:ask:murder")
async def murder_ask(call: CallbackQuery, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    err = _check_can_act(user, "murder")
    if err == "jail":
        await ack(call)
        return await _jail_screen(call, user)
    if err:
        return await ack(call, err, alert=True)
    await ack(call)
    m = CRIMES["murder"]
    lo, hi = crime_logic.reward_range(user, "murder")
    text = (
        f"💀 <b>МОКРУХА</b>\n{SEP}\n"
        f"Шанс успеха: <b>{round(crime_logic.solo_chance(user, 'murder') * 100)}%</b>\n"
        f"Награда: <b>+{fmt(lo)}–{fmt(hi)}$</b>\n\n"
        f"⚠️ <b>При провале ты потеряешь ВСЕ деньги и один случайный бизнес</b>, "
        f"потеряешь {m['hp'][0]}–{m['hp'][1]} HP и сядешь в тюрьму на {m['jail']} мин.\n\n"
        f"<i>Ты уверен?</i>"
    )
    img = await render_scene("murder", "МОКРУХА", "Ставка — всё имущество")
    await show(call, text, kb([("💀 Иду на дело", "crime:go:murder")], [("◀️ Передумал", "crime")]), photo=img)


@router.callback_query(F.data == "crime:go:murder")
async def murder_go(call: CallbackQuery, session, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    await _run_solo(call, session, user, "murder")


@router.callback_query(F.data == "crime:bail")
async def bail(call: CallbackQuery, session, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    if not economy.jail_left(user):
        await ack(call, "Ты и так на свободе")
        return await _show_crime_menu(call, user)
    price = bail_price(user)
    if user.money < price:
        return await ack(call, f"Не хватает {fmt(price - user.money)}$ на адвоката", alert=True)
    await economy.change_money(session, user, -price, "bail", "залог")
    user.jail_until = None
    await ack(call, "Адвокат вытащил тебя на свободу!", alert=True)
    img = await render_scene("crime", "НА СВОБОДЕ", "Адвокат отработал")
    await show(call, f"🔓 <b>Ты на свободе!</b>\nАдвокат получил {fmt(price)}$. Больше не попадайся.",
               kb([("🔫 Криминал", "crime"), ("🏠 Меню", "menu")]), photo=img)


# ───────────────────────── Разборка (PvP) ─────────────────────────
@router.callback_query(F.data == "crime:fight")
async def fight_start(call: CallbackQuery, state: FSMContext, user):
    if user is None:
        await ack(call)
        return await need_start(call)
    err = _check_can_act(user)
    if err == "jail":
        await ack(call)
        return await _jail_screen(call, user)
    if err:
        return await ack(call, err, alert=True)
    left = _cd_left(user.tg_id, "fight")
    if left:
        return await ack(call, f"⏳ Рано. Подожди ещё {left} с", alert=True)
    await ack(call)
    await state.set_state(Fight.target)
    await show(
        call,
        f"⚔️ <b>Разборка</b>\n{SEP}\nНапиши <b>ник</b> игрока, с которым хочешь разобраться.\n\n"
        f"<i>Победитель забирает {round(FIGHT['steal_pct'] * 100)}% денег проигравшего. "
        f"Шансы зависят от уровня и здоровья.</i>",
        kb([("◀️ Отмена", "crime")]),
        photo=await render_scene("fight", "РАЗБОРКА", "Кто сильнее — тот и прав"),
    )


@router.message(Fight.target, F.text, ~F.text.startswith("/"))
async def fight_target(message: Message, state: FSMContext, session, user):
    await state.clear()
    if user is None:
        return await need_start(message)
    err = _check_can_act(user)
    if err == "jail":
        return await _jail_screen(message, user)
    if err:
        return await message.answer(err, reply_markup=kb([("🔫 Криминал", "crime")]))

    again = kb([("⚔️ Другой соперник", "crime:fight")], [("🔫 Криминал", "crime"), ("🏠 Меню", "menu")])
    target = await economy.get_user_by_nick(session, message.text)
    if target is None:
        return await message.answer("🤷 Игрока с таким ником нет.", reply_markup=again)
    if target.id == user.id:
        return await message.answer("🙃 С собой драться нельзя.", reply_markup=again)
    if target.is_banned:
        return await message.answer("🚫 Этот игрок забанен.", reply_markup=again)
    if economy.jail_left(target):
        return await message.answer("🔒 Соперник за решёткой — не достать.", reply_markup=again)
    if target.money < FIGHT["min_target_money"]:
        return await message.answer("🪙 У него нечего брать — совсем нищий.", reply_markup=again)
    economy.apply_regen(target)

    _set_cd(user.tg_id, "fight", FIGHT["cd"])
    res = await crime_logic.run_fight(session, user, target)
    img = await image_gen.render_crime(res.title, res.lines, res.success, res.bg)
    caption = res.caption + (f"\n\n🎉 <b>НОВЫЙ УРОВЕНЬ: {user.level}!</b>" if res.levelup else "")
    caption += f"\n\n💵 Баланс: {fmt(user.money)}$ · {hp_line(user.hp)}"
    await show(message, caption, again, photo=img)

    # Уведомляем соперника
    try:
        taken = res.extra["taken"]
        if res.success:
            note = (f"⚔️ <b>{user.nickname}</b> наехал на тебя и забрал <b>{fmt(taken)}$</b>.\n"
                    f"❤️ Ты потерял {res.extra['hp_loss']} HP.")
            if res.extra["defender_fee"] is not None:
                note += f"\n🏥 Ты отключился, больничный счёт: {fmt(res.extra['defender_fee'])}$."
        else:
            note = f"🛡 <b>{user.nickname}</b> наехал на тебя, но ты отбился и получил <b>{fmt(taken)}$</b>!"
        await message.bot.send_message(target.tg_id, note)
    except Exception as e:  # соперник мог заблокировать бота
        log.info("Не удалось уведомить %s: %s", target.tg_id, e)
