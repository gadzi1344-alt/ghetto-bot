# -*- coding: utf-8 -*-
"""Все игровые константы в одном месте — удобно балансировать."""

START_MONEY = 500
MAX_HP = 100
HOSPITAL_HP = 20          # с каким HP выписывают из больницы после "смерти"
HOSPITAL_FEE_PCT = 0.05   # больничный счёт после "смерти" (% от денег)
REGEN_SECONDS = 120       # +1 HP каждые 2 минуты
HEAL_COST = 3             # цена лечения за 1 HP
MIN_HP_FOR_CRIME = 20     # с меньшим HP на дело не пойдёшь
BAIL_PER_MINUTE = 150     # залог за минуту тюрьмы
MAX_ACCUM_HOURS = 24      # доход бизнеса копится максимум столько часов

BUSINESSES = {
    "kiosk":   {"name": "Ларёк",       "emoji": "🏪", "price": 1_000,   "income": 50,    "accent": (255, 205, 60)},
    "carwash": {"name": "Автомойка",   "emoji": "🚿", "price": 5_000,   "income": 300,   "accent": (0, 225, 255)},
    "club":    {"name": "Клуб",        "emoji": "🎧", "price": 25_000,  "income": 1_500, "accent": (255, 60, 210)},
    "oil":     {"name": "Нефтевышка",  "emoji": "🛢", "price": 100_000, "income": 8_000, "accent": (110, 255, 90)},
}
LEVEL_INCOME = {1: 1, 2: 2, 3: 3}        # множитель дохода по уровню
UPGRADE_PRICE_K = {2: 1.5, 3: 3.0}       # цена улучшения = цена бизнеса * k

LOCATIONS = {
    "ghetto":     {"name": "Гетто",          "emoji": "🏚", "cost": 0,     "min_level": 1, "reward": 1.0, "success": 0.00,
                   "desc": "Родной район. Всё привычно, копы ленивые."},
    "center":     {"name": "Центр",          "emoji": "🏙", "cost": 300,   "min_level": 1, "reward": 1.3, "success": -0.04,
                   "desc": "Витрины, камеры и жирные кошельки."},
    "industrial": {"name": "Промзона",       "emoji": "🏭", "cost": 800,   "min_level": 2, "reward": 1.7, "success": -0.07,
                   "desc": "Склады, фуры и мало свидетелей."},
    "elite":      {"name": "Элитный район",  "emoji": "💎", "cost": 3_000, "min_level": 4, "reward": 2.6, "success": -0.12,
                   "desc": "Особняки, охрана и очень большие деньги."},
}

CRIMES = {
    "rob": {
        "name": "Ограбление", "emoji": "🔫", "chance": 0.70, "reward": (150, 450),
        "hp": (10, 25), "fine": (50, 200), "jail": 3, "cd": 45, "xp": 15, "score": 1, "min_level": 1,
    },
    "car": {
        "name": "Угон машины", "emoji": "🚗", "chance": 0.60, "reward": (400, 1400),
        "hp": (10, 30), "fine": (100, 400), "jail": 5, "cd": 90, "xp": 25, "score": 2, "min_level": 1,
    },
    "murder": {
        "name": "Мокруха", "emoji": "💀", "chance": 0.35, "reward": (3000, 9000),
        "hp": (30, 50), "fine": 0, "jail": 15, "cd": 300, "xp": 100, "score": 5, "min_level": 2,
    },
}
FIGHT = {"cd": 60, "steal_pct": 0.10, "steal_cap": 10_000, "hp": (15, 30), "xp": 30, "score": 2, "min_target_money": 100}

BONUS_BASE = 200
BONUS_STEP = 150
BONUS_MAX_STREAK = 10
BONUS_COOLDOWN = 24 * 3600
BONUS_STREAK_WINDOW = 48 * 3600
