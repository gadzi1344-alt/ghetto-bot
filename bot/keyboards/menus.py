# -*- coding: utf-8 -*-
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def kb(*rows: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    """kb([("Текст", "callback")], [("Ещё", "cb2"), ("Ещё", "cb3")])"""
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=t, callback_data=d) for t, d in row] for row in rows]
    )


def main_menu(is_admin: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [("👤 Профиль", "profile"), ("🏢 Бизнесы", "biz")],
        [("🔫 Криминал", "crime"), ("🗺 Районы", "city")],
        [("🏥 Больница", "hosp"), ("🏆 Топ", "top")],
        [("🎁 Ежедневный бонус", "bonus")],
    ]
    if is_admin:
        rows.append([("👮 Админ-панель", "adm")])
    return kb(*rows)


def back_kb(to: str = "menu", text: str = "◀️ Назад") -> InlineKeyboardMarkup:
    return kb([(text, to)])
