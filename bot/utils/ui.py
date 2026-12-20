# -*- coding: utf-8 -*-
"""Единая функция показа экрана: умеет и текст, и картинку, и навигацию кнопками."""
import logging

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import BufferedInputFile, CallbackQuery, InlineKeyboardMarkup, Message

log = logging.getLogger(__name__)


async def show(
    target: Message | CallbackQuery,
    text: str,
    kb: InlineKeyboardMarkup | None = None,
    photo: bytes | None = None,
) -> None:
    is_cb = isinstance(target, CallbackQuery)
    msg = target.message if is_cb else target
    bot = target.bot
    chat_id = target.from_user.id if is_cb else msg.chat.id

    # Текст → текст: просто редактируем сообщение (плавная навигация)
    if is_cb and isinstance(msg, Message) and photo is None and not msg.photo:
        try:
            await msg.edit_text(text, reply_markup=kb)
            return
        except TelegramBadRequest as e:
            if "not modified" in str(e):
                return
            log.warning("edit_text не удался: %s", e)

    # Иначе удаляем старое сообщение и шлём новое
    if is_cb and isinstance(msg, Message):
        try:
            await msg.delete()
        except Exception:
            pass

    if photo is not None:
        await bot.send_photo(chat_id, BufferedInputFile(photo, filename="card.jpg"), caption=text, reply_markup=kb)
    else:
        await bot.send_message(chat_id, text, reply_markup=kb)


async def ack(event: Message | CallbackQuery, text: str | None = None, alert: bool = False) -> None:
    """Убираем «часики» на кнопке."""
    if isinstance(event, CallbackQuery):
        try:
            await event.answer(text, show_alert=alert)
        except Exception:
            pass
