# -*- coding: utf-8 -*-
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from bot.database.models import Business, User
from bot.handlers.start import need_start
from bot.keyboards.menus import kb
from bot.services import economy
from bot.services.scenes import render_scene
from bot.utils.helpers import SEP, fmt
from bot.utils.ui import ack, show

router = Router()
MEDALS = ["🥇", "🥈", "🥉"]
TABS = {"money": "💰 Деньги", "biz": "🏢 Бизнесы", "crime": "🔫 Криминал"}


async def _ranking(session, tab: str) -> list[tuple[User, float]]:
    """Возвращает полный отсортированный список (игрок, значение)."""
    users = list(await session.scalars(select(User).where(User.is_banned.is_(False))))
    if tab == "money":
        rows = [(u, u.money) for u in users]
    elif tab == "crime":
        rows = [(u, u.crime_score) for u in users]
    else:
        income: dict[int, float] = {}
        for b in await session.scalars(select(Business)):
            income[b.owner_id] = income.get(b.owner_id, 0) + economy.income_per_hour(b.type, b.level)
        rows = [(u, income.get(u.id, 0)) for u in users]
    return sorted(rows, key=lambda r: r[1], reverse=True)


def _value(tab: str, v: float) -> str:
    return {"money": f"{fmt(v)}$", "biz": f"{fmt(v)}$/ч", "crime": f"{fmt(v)} очк."}[tab]


@router.message(Command("top"))
@router.callback_query(F.data.startswith("top"))
async def top(event: Message | CallbackQuery, session, user):
    await ack(event)
    if user is None:
        return await need_start(event)
    tab = "money"
    if isinstance(event, CallbackQuery) and ":" in event.data:
        tab = event.data.split(":", 1)[1]
        if tab not in TABS:
            tab = "money"

    ranking = await _ranking(session, tab)
    lines = []
    for i, (u, v) in enumerate(ranking[:10]):
        medal = MEDALS[i] if i < 3 else f"{i + 1}."
        me = " ← ты" if u.id == user.id else ""
        lines.append(f"{medal} <b>{u.nickname}</b> · ур.{u.level} — {_value(tab, v)}{me}")
    place = next((i + 1 for i, (u, _) in enumerate(ranking) if u.id == user.id), None)
    total = len(ranking)
    text = (
        f"🏆 <b>Топ игроков — {TABS[tab]}</b>\n{SEP}\n" + ("\n".join(lines) or "Пока никого нет") +
        f"\n{SEP}\nТвоё место: <b>{place or '—'}</b> из {total}"
    )
    tabs_row = [(("• " if k == tab else "") + name, f"top:{k}") for k, name in TABS.items()]
    img = await render_scene("top", "ТОП ИГРОКОВ", "Кто здесь главный?")
    await show(event, text, kb(tabs_row, [("🏠 Меню", "menu")]), photo=img)
