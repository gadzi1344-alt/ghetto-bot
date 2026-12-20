# -*- coding: utf-8 -*-
from bot.utils.game_data import MAX_HP

SEP = "━━━━━━━━━━━━━━━━━━"


def fmt(n: int | float) -> str:
    """12345 -> '12 345'"""
    return f"{int(n):,}".replace(",", " ")


def fmt_secs(seconds: float) -> str:
    s = int(max(0, seconds))
    m, sec = divmod(s, 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h} ч {m} мин"
    if m:
        return f"{m} мин {sec} с"
    return f"{sec} с"


def bar(frac: float, n: int = 10) -> str:
    frac = max(0.0, min(1.0, frac))
    filled = round(n * frac)
    return "▰" * filled + "▱" * (n - filled)


def hp_line(hp: int, max_hp: int = MAX_HP) -> str:
    return f"❤️ {hp}/{max_hp} {bar(hp / max_hp)}"
