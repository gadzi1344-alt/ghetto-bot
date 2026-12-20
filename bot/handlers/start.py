# -*- coding: utf-8 -*-
import re

from aiogram import F, Router
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.config import ADMIN_IDS
from bot.keyboards.menus import main_menu
from bot.services import economy
from bot.utils.game_data import LOCATIONS, MAX_HP, START_MONEY
from bot.utils.helpers import SEP, fmt, hp_line
from bot.utils.ui import ack, show

router = Router()
fallback_router = Router()

NICK_RE = re.compile(r"^[A-Za-zА-Яа-яЁё0-9_\-]{3,16}$")


class Reg(StatesGroup):
    nickname = State()


def menu_text(user) -> str:
    loc = LOCATIONS[user.location]
    jail = economy.jail_left(user)
    status = "\n🔒 <b>Ты в тюрьме!</b> Загляни в «Криминал»." if jail else ""
    return (
        f"🏠 <b>Главное меню</b>\n{SEP}\n"
        f"👤 <b>{user.nickname}</b> · ур. {user.level}\n"
        f"💵 Деньги: <b>{fmt(user.money)}$</b>\n"
        f"{hp_line(user.hp)}\n"
        f"📍 Район: {loc['emoji']} {loc['name']}{status}\n{SEP}\n"
        f"<i>Выбери, чем займёшься 👇</i>"
    )


async def send_menu(target, user) -> None:
    await show(target, menu_text(user), main_menu(user.tg_id in ADMIN_IDS))


async def need_start(target) -> None:
    await ack(target, "Сначала нажми /start", alert=True)
    if isinstance(target, Message):
        await target.answer("👋 Сначала зарегистрируйся: /start")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, user):
    await state.clear()
    if user:
        await send_menu(message, user)
        return
    await state.set_state(Reg.nickname)
    await message.answer(
        f"🔥 <b>ДОБРО ПОЖАЛОВАТЬ В ГЕТТО</b> 🔥\n{SEP}\n"
        f"Ты — никто с пустыми карманами: <b>{START_MONEY}$</b> и <b>{MAX_HP} HP</b>.\n\n"
        f"🔫 Грабь, угоняй и выбивай долги\n"
        f"🏢 Покупай бизнесы — они платят каждый час\n"
        f"🏥 Следи за здоровьем и не попадайся копам\n"
        f"🏆 Стань королём района\n{SEP}\n"
        f"Придумай себе <b>ник</b> (3–16 символов: буквы, цифры, _ и -):"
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
    await state.clear()
    await message.answer(
        f"✅ <b>{nick}</b>, добро пожаловать в игру!\n"
        f"Тебе выдали <b>{START_MONEY}$</b> на старт. Не потрать всё в первый день 😉"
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


@router.message(Command("id"))
async def cmd_id(message: Message):
    await message.answer(f"🆔 Твой Telegram ID: <code>{message.from_user.id}</code>")


@fallback_router.message(StateFilter(None), F.text, ~F.text.startswith("/"))
async def unknown_text(message: Message, user):
    if user is None:
        await message.answer("👋 Нажми /start, чтобы начать игру.")
    else:
        await message.answer("🤔 Не понял. Открой меню: /menu")
