# -*- coding: utf-8 -*-
"""
Настройки бота.

Порядок получения значений:
1. Переменные окружения (Railway → Variables) — приоритет.
2. Файл .env в корне проекта.
3. Если токена нет и запуск идёт в консоли — бот САМ СПРОСИТ токен и ID админа
   и сохранит их в .env, чтобы больше не спрашивать.
"""
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
load_dotenv(ENV_FILE)


def _save_env(values: dict[str, str]) -> None:
    """Дописываем/обновляем значения в .env."""
    lines: list[str] = []
    if ENV_FILE.exists():
        lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    for key, val in values.items():
        for i, line in enumerate(lines):
            if line.startswith(f"{key}="):
                lines[i] = f"{key}={val}"
                break
        else:
            lines.append(f"{key}={val}")
        os.environ[key] = val
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _ask_interactive() -> None:
    print("\n" + "━" * 40)
    print("🤖 Первый запуск — нужно настроить бота")
    print("━" * 40)
    token = ""
    while ":" not in token:
        token = input("🔑 Введи токен бота (от @BotFather): ").strip()
        if ":" not in token:
            print("⚠️  Токен выглядит как 123456:ABC... — попробуй ещё раз.")
    admins = input("🆔 Твой Telegram ID для админки (можно несколько через запятую, Enter — пропустить): ").strip()
    _save_env({"BOT_TOKEN": token, "ADMIN_IDS": admins})
    print("✅ Сохранено в .env — в следующий раз спрашивать не буду.\n")


if ":" not in os.getenv("BOT_TOKEN", ""):
    if sys.stdin and sys.stdin.isatty():
        _ask_interactive()
    else:
        sys.exit(
            "❌ Не задан BOT_TOKEN.\n"
            "Railway → сервис → Variables → добавь BOT_TOKEN (и ADMIN_IDS)."
        )

# Адрес мини-аппа (на Railway берётся из публичного домена)
_domain = os.getenv("RAILWAY_PUBLIC_DOMAIN", "")
WEBAPP_URL: str = os.getenv("WEBAPP_URL", f"https://{_domain}" if _domain else "")

BOT_TOKEN: str = os.environ["BOT_TOKEN"].strip()

# ID админов (через запятую)
ADMIN_IDS: set[int] = {
    int(x) for x in re.split(r"[,\s;]+", os.getenv("ADMIN_IDS", "")) if x.strip().lstrip("-").isdigit()
}

# Путь к SQLite: на Railway это Volume /data, локально — папка data/ в проекте
_default_db = (
    "/data/bot.db"
    if Path("/data").is_dir() and os.access("/data", os.W_OK)
    else str(ROOT / "data" / "bot.db")
)
DB_PATH: str = os.getenv("DB_PATH", _default_db)
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
