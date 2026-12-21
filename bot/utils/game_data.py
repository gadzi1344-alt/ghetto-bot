# -*- coding: utf-8 -*-
"""Все игровые константы в одном месте — удобно балансировать."""

START_MONEY = 500
REF_BONUS_INVITER = 1000  # тому, кто пригласил
REF_BONUS_FRIEND = 500    # новичку по ссылке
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


# ───────────────────────── Работы ─────────────────────────
# location — где находится работа; minutes — длительность смены; pay — зарплата за смену
JOBS = {
    "loader":  {"name": "Грузчик",             "emoji": "📦", "location": "ghetto",     "min_level": 1, "minutes": 3,  "pay": (250, 400),   "xp": 8,  "accent": (255, 170, 50)},
    "taxi":    {"name": "Таксист",             "emoji": "🚕", "location": "center",     "min_level": 2, "minutes": 6,  "pay": (700, 1000),  "xp": 18, "accent": (255, 220, 60)},
    "welder":  {"name": "Сварщик на заводе",   "emoji": "🏭", "location": "industrial", "min_level": 3, "minutes": 10, "pay": (1600, 2300), "xp": 35, "accent": (110, 255, 90)},
}

# ───────────────────────── Автосалон ─────────────────────────
# bonus — прибавка к шансу успеха любого дела; машина также делает проезд между районами бесплатным
CARS = {
    "zhiguli": {"name": "Жигули 2107",       "price": 4_000,   "bonus": 0.02, "accent": (255, 170, 50),  "elite_only": False},
    "granta":  {"name": "Лада Гранта",       "price": 9_000,   "bonus": 0.03, "accent": (0, 225, 255),   "elite_only": False},
    "bmw":     {"name": "BMW M5",            "price": 40_000,  "bonus": 0.05, "accent": (80, 140, 255),  "elite_only": False},
    "gelik":   {"name": "Mercedes G-Class",  "price": 150_000, "bonus": 0.08, "accent": (255, 60, 210),  "elite_only": True},
    "lambo":   {"name": "Lamborghini",       "price": 600_000, "bonus": 0.12, "accent": (110, 255, 90),  "elite_only": True},
}
CAR_RESALE = 0.6   # при продаже / trade-in возвращается 60% цены

# ───────────────────────── Казино ─────────────────────────
CASINO_LOCATIONS = {"center": 20_000, "elite": 250_000}   # район -> максимальная ставка
CASINO_MIN_BET = 50
CASINO_BETS = [100, 500, 1_000, 5_000, 25_000]
CASINO_DEFAULT_BET = 500

SLOT_WEIGHTS = {"cherry": 8, "lemon": 7, "bell": 5, "star": 3, "diamond": 2, "seven": 1}
SLOT_THREE = {"cherry": 5, "lemon": 9, "bell": 18, "star": 36, "diamond": 72, "seven": 180}
SLOT_PAIR_CHERRY = 2   # две вишни (без тройки)
SLOT_NAMES = {"cherry": "Вишни", "lemon": "Лимоны", "bell": "Колокольчики", "star": "Звёзды", "diamond": "Бриллианты", "seven": "СЕМЁРКИ"}

ROULETTE_RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
ROULETTE_ORDER = [0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10, 5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26]
# тип ставки -> (название, множитель выплаты)
ROULETTE_BETS = {
    "red": ("🔴 Красное", 2), "black": ("⚫ Чёрное", 2), "zero": ("🟢 Зеро", 36),
    "even": ("Чётное", 2), "odd": ("Нечётное", 2), "low": ("1–18", 2), "high": ("19–36", 2),
    "d1": ("1–12", 3), "d2": ("13–24", 3), "d3": ("25–36", 3),
}

HL_RTP = 0.95   # «Больше или меньше»: множитель = 0.95 / вероятность
CARD_NAMES = {1: "A", 11: "J", 12: "Q", 13: "K"}

# Какие места доступны в каком районе
PLACES = {
    "ghetto":     ["jobs"],
    "center":     ["jobs", "casino", "salon"],
    "industrial": ["jobs"],
    "elite":      ["casino", "salon"],
}
