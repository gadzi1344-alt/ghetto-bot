# -*- coding: utf-8 -*-
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from bot.config import WEBAPP_URL


def kb(*rows: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    """kb([("Текст", "callback")], [("Ещё", "cb2"), ("Ещё", "cb3")])"""
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=t, callback_data=d) for t, d in row] for row in rows]
    )


def main_menu(is_admin: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [("👤 Профиль", "profile"), ("🏢 Бизнесы", "biz")],
        [("🔫 Криминал", "crime"), ("🌆 Город", "city")],
        [("🏥 Больница", "hosp"), ("🏆 Топ", "top")],
        [("🎁 Ежедневный бонус", "bonus")],
    ]
    if is_admin:
        rows.append([("👮 Админ-панель", "adm")])
    markup = kb(*rows)
    if WEBAPP_URL:
        markup.inline_keyboard.insert(0, [InlineKeyboardButton(text="📱 Открыть приложение", web_app=WebAppInfo(url=WEBAPP_URL))])
    return markup


def back_kb(to: str = "menu", text: str = "◀️ Назад") -> InlineKeyboardMarkup:
    return kb([(text, to)])
