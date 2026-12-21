# -*- coding: utf-8 -*-
import re

from aiogram import F, Router
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, Message,
    ReplyKeyboardMarkup, WebAppInfo,
)

from bot.config import ADMIN_IDS, WEBAPP_URL
from bot.keyboards.menus import main_menu
from bot.services import economy
from bot.services.scenes import render_scene
from bot.utils.game_data import CARS, LOCATIONS, MAX_HP, REF_BONUS_FRIEND, REF_BONUS_INVITER, START_MONEY
from bot.utils.helpers import SEP, fmt, fmt_secs, hp_line
from bot.utils.ui import ack, show

router = Router()
fallback_router = Router()

NICK_RE = re.compile(r"^[A-Za-zА-Яа-яЁё0-9_\-]{3,16}$")


PLAY = "🎮 Играть"
play_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=PLAY)]], resize_keyboard=True, is_persistent=True,
)


class Reg(StatesGroup):
    nickname = State()


def menu_text(user) -> str:
    loc = LOCATIONS[user.location]
    jail = economy.jail_left(user)
    status = "\n🔒 <b>Ты в тюрьме!</b> Загляни в «Криминал»." if jail else ""
    if user.car in CARS:
        status += f"\n🚗 Машина: {CARS[user.car]['name']}"
    job_state, job_left = economy.job_status(user)
    if job_state == "working":
        status += f"\n💼 На смене ещё {fmt_secs(job_left)}"
    elif job_state == "done":
        status += "\n💼 <b>Смена закончена — забери зарплату!</b> (Город → Работа)"
    return (
        f"🏠 <b>Главное меню</b>\n{SEP}\n"
        f"👤 <b>{user.nickname}</b> · ур. {user.level}\n"
        f"💵 Деньги: <b>{fmt(user.money)}$</b>\n"
        f"{hp_line(user.hp)}\n"
        f"📍 Район: {loc['emoji']} {loc['name']}{status}\n{SEP}\n"
        f"<i>Выбери, чем займёшься 👇</i>"
    )


async def send_menu(target, user) -> None:
    img = await render_scene("main", "ГЛАВНОЕ МЕНЮ", "Выбери, чем займёшься")
    await show(target, menu_text(user), main_menu(user.tg_id in ADMIN_IDS), photo=img)


async def need_start(target) -> None:
    await ack(target, "Сначала нажми /start", alert=True)
    if isinstance(target, Message):
        await target.answer("👋 Сначала зарегистрируйся: /start")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, user):
    # ссылка друга: /start ref_<tg_id>; помним её, даже если /start нажали повторно
    ref = (await state.get_data()).get("ref")
    arg = (message.text or "").partition(" ")[2]
    if arg.startswith("ref_") and arg[4:].isdigit():
        ref = int(arg[4:])
    await state.clear()
    if user:
        await message.answer("Кнопка «Играть» теперь внизу 👇", reply_markup=play_kb)
        await send_menu(message, user)
        return
    await state.set_state(Reg.nickname)
    await state.update_data(ref=ref)
    img = await render_scene("welcome", "ДОБРО ПОЖАЛОВАТЬ", "Гетто ждёт тебя")
    await show(
        message,
        f"🔥 <b>ДОБРО ПОЖАЛОВАТЬ В ГЕТТО</b> 🔥\n{SEP}\n"
        f"Ты — никто с пустыми карманами: <b>{START_MONEY}$</b> и <b>{MAX_HP} HP</b>.\n\n"
        f"🔫 Грабь, угоняй и выбивай долги\n"
        f"🏢 Покупай бизнесы — они платят каждый час\n"
        f"🏥 Следи за здоровьем и не попадайся копам\n"
        f"🏆 Стань королём района\n{SEP}\n"
        f"Придумай себе <b>ник</b> (3–16 символов: буквы, цифры, _ и -):",
        photo=img,
    )


@router.message(Reg.nickname, F.text, ~F.text.startswith("/"))
async def reg_nick(message: Message, state: FSMContext, session, user):
    nick = message.text.strip()
    if not NICK_RE.match(nick):
        await message.answer("⚠️ Ник должен быть 3–16 символов: буквы, цифры, _ и -. Без пробелов. Попробуй ещё раз:")
        return
    if await economy.get_user_by_nick(session, nick):
        await message.answer("⚠️ Этот ник уже занят. Придумай другой:")
        return
    if user is None:
        user = await economy.create_user(session, message.from_user.id, message.from_user.username, nick)
        ref = (await state.get_data()).get("ref")
        inviter = await economy.get_user(session, ref) if ref else None
        if inviter and inviter.id != user.id and not inviter.is_banned:
            user.referrer_id = inviter.id
            await economy.change_money(session, inviter, REF_BONUS_INVITER, "referral", nick)
            await economy.change_money(session, user, REF_BONUS_FRIEND, "ref_start", inviter.nickname)
            await message.answer(f"🤝 Бонус за приглашение: <b>+{REF_BONUS_FRIEND}$</b>")
            try:
                await message.bot.send_message(inviter.tg_id, f"🤝 {nick} пришёл по твоей ссылке: <b>+{REF_BONUS_INVITER}$</b>")
            except Exception:
                pass  # пригласивший мог заблокировать бота
    await state.clear()
    await message.answer(
        f"✅ <b>{nick}</b>, добро пожаловать в игру!\n"
        f"Тебе выдали <b>{START_MONEY}$</b> на старт. Не потрать всё в первый день 😉",
        reply_markup=play_kb,
    )
    await send_menu(message, user)


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext, user):
    await state.clear()
    if user is None:
        return await need_start(message)
    await send_menu(message, user)


@router.callback_query(F.data == "menu")
async def cb_menu(call: CallbackQuery, state: FSMContext, user):
    await state.clear()
    await ack(call)
    if user is None:
        return await need_start(call)
    await send_menu(call, user)


# Приложение открываем inline-кнопкой: с кнопки клавиатуры Telegram не передаёт данные игрока
@router.message(Command("play"))
@router.message(F.text == PLAY)
async def play(message: Message, state: FSMContext, user):
    await state.clear()
    if user is None:
        return await need_start(message)
    if not WEBAPP_URL:
        await message.answer("⚠️ Приложение не настроено: в Railway не задан WEBAPP_URL.")
        return
    button = InlineKeyboardButton(text="📱 Открыть приложение", web_app=WebAppInfo(url=WEBAPP_URL))
    await message.answer("🎮 Погнали!", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[button]]))


@router.message(Command("id"))
async def cmd_id(message: Message):
    await message.answer(f"🆔 Твой Telegram ID: <code>{message.from_user.id}</code>")


@fallback_router.message(StateFilter(None), F.text, ~F.text.startswith("/"))
async def unknown_text(message: Message, user):
    if user is None:
        await message.answer("👋 Нажми /start, чтобы начать игру.")
    else:
        await message.answer("🤔 Не понял. Открой меню: /menu")
