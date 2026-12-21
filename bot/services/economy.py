# -*- coding: utf-8 -*-
"""Экономика: деньги, HP, опыт, тюрьма, бизнесы, бонус."""
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import AdminLog, Business, Setting, Transaction, User
import random

from bot.utils.game_data import (
    CAR_RESALE, CARS, JOBS,
    BONUS_BASE, BONUS_COOLDOWN, BONUS_MAX_STREAK, BONUS_STEP, BONUS_STREAK_WINDOW,
    BUSINESSES, HEAL_COST, HOSPITAL_FEE_PCT, HOSPITAL_HP, LEVEL_INCOME, MAX_ACCUM_HOURS,
    MAX_HP, REGEN_SECONDS, START_MONEY, UPGRADE_PRICE_K,
)
from bot.utils.helpers import fmt

log = logging.getLogger(__name__)

# Глобальные множители дохода (меняются админом), храним в памяти + в таблице settings
GLOBAL_MULT: dict[str, float] = {}


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ───────────────────────── Пользователи ─────────────────────────
async def get_user(session: AsyncSession, tg_id: int) -> User | None:
    return await session.scalar(select(User).where(User.tg_id == tg_id))


async def get_user_by_nick(session: AsyncSession, nick: str) -> User | None:
    return await session.scalar(select(User).where(User.nick_key == nick.strip().casefold()))


async def find_target(session: AsyncSession, token: str) -> User | None:
    """Ищем игрока по нику или Telegram ID."""
    token = token.strip().lstrip("@")
    if token.isdigit():
        found = await get_user(session, int(token))
        if found:
            return found
    return await get_user_by_nick(session, token)


async def create_user(session: AsyncSession, tg_id: int, username: str | None, nickname: str) -> User:
    user = User(
        tg_id=tg_id, username=username, nickname=nickname, nick_key=nickname.casefold(),
        money=START_MONEY, hp=MAX_HP, level=1, xp=0, location="ghetto", last_hp_update=now(),
    )
    session.add(user)
    await session.flush()
    session.add(Transaction(user_id=user.id, amount=START_MONEY, type="start", meta="стартовый капитал"))
    return user


async def change_money(session: AsyncSession, user: User, delta: int, ttype: str, meta: str = "") -> int:
    """Меняем баланс (не уходим в минус) и пишем транзакцию. Возвращает реальное изменение."""
    new_value = max(0, user.money + int(delta))
    actual = new_value - user.money
    user.money = new_value
    if actual:
        session.add(Transaction(user_id=user.id, amount=actual, type=ttype, meta=meta))
    return actual


async def log_admin(session: AsyncSession, admin_id: int, action: str, target_id: int | None = None, meta: str = "") -> None:
    session.add(AdminLog(admin_id=admin_id, action=action, target_id=target_id, meta=meta))


# ───────────────────────── HP / тюрьма / опыт ─────────────────────────
def apply_regen(user: User) -> None:
    """Пассивное восстановление HP: +1 каждые REGEN_SECONDS."""
    if user.hp >= MAX_HP:
        return  # здоров — ничего не пишем в БД (damage() сам выставит время урона)
    t = now()
    last = user.last_hp_update or t
    gained = int((t - last).total_seconds() // REGEN_SECONDS)
    if gained > 0:
        user.hp = min(MAX_HP, user.hp + gained)
        user.last_hp_update = t if user.hp >= MAX_HP else last + timedelta(seconds=gained * REGEN_SECONDS)
    elif user.last_hp_update is None:
        user.last_hp_update = t


async def damage(session: AsyncSession, user: User, dmg: int) -> int | None:
    """
    Наносим урон. Если HP упало до 0 — игрок попадает в больницу:
    HP = HOSPITAL_HP и списывается больничный счёт. Возвращает сумму счёта (или None).
    """
    user.hp -= dmg
    user.last_hp_update = now()
    if user.hp > 0:
        return None
    user.hp = HOSPITAL_HP
    paid = await change_money(session, user, -int(user.money * HOSPITAL_FEE_PCT), "hospital", "больничный счёт")
    return -paid


def jail_left(user: User) -> int:
    """Сколько секунд осталось сидеть (0 — на свободе)."""
    if user.jail_until and user.jail_until > now():
        return int((user.jail_until - now()).total_seconds()) + 1
    return 0


def send_to_jail(user: User, minutes: int) -> None:
    user.jail_until = now() + timedelta(minutes=minutes)


def level_for_xp(xp: int) -> int:
    return int((xp / 80) ** 0.5) + 1


def xp_bounds(level: int) -> tuple[int, int]:
    """XP, с которого начинается текущий уровень, и XP следующего уровня."""
    return 80 * (level - 1) ** 2, 80 * level ** 2


def add_xp(user: User, amount: int) -> bool:
    """Начисляем опыт. True — если повысился уровень."""
    old = user.level
    user.xp += amount
    user.level = level_for_xp(user.xp)
    return user.level > old


# ───────────────────────── Бизнесы ─────────────────────────
def income_per_hour(btype: str, level: int) -> float:
    return BUSINESSES[btype]["income"] * LEVEL_INCOME[level] * GLOBAL_MULT.get(btype, 1.0)


def pending_income(biz: Business) -> int:
    hours = min((now() - biz.last_collect).total_seconds() / 3600, MAX_ACCUM_HOURS)
    return int(income_per_hour(biz.type, biz.level) * max(0.0, hours))


async def get_businesses(session: AsyncSession, user_id: int) -> list[Business]:
    rows = await session.scalars(select(Business).where(Business.owner_id == user_id))
    return list(rows)


def upgrade_price(btype: str, next_level: int) -> int:
    return int(BUSINESSES[btype]["price"] * UPGRADE_PRICE_K[next_level])


async def buy_business(session: AsyncSession, user: User, btype: str) -> tuple[bool, str]:
    cfg = BUSINESSES.get(btype)
    if not cfg:
        return False, "Такого бизнеса нет"
    if any(b.type == btype for b in await get_businesses(session, user.id)):
        return False, "Этот бизнес у тебя уже есть"
    if user.money < cfg["price"]:
        return False, f"Не хватает {fmt(cfg['price'] - user.money)}$"
    await change_money(session, user, -cfg["price"], "business_buy", btype)
    session.add(Business(owner_id=user.id, type=btype, level=1, last_collect=now()))
    add_xp(user, 25)
    return True, f"{cfg['emoji']} {cfg['name']} куплен! Теперь он приносит деньги."


async def upgrade_business(session: AsyncSession, user: User, btype: str) -> tuple[bool, str]:
    biz = next((b for b in await get_businesses(session, user.id) if b.type == btype), None)
    if biz is None:
        return False, "Сначала купи бизнес"
    if biz.level >= 3:
        return False, "Уже максимальный уровень"
    price = upgrade_price(btype, biz.level + 1)
    if user.money < price:
        return False, f"Не хватает {fmt(price - user.money)}$"
    # Сначала забираем накопленный доход по старой ставке
    gained = pending_income(biz)
    if gained:
        await change_money(session, user, gained, "income", f"{btype} (перед улучшением)")
    biz.last_collect = now()
    await change_money(session, user, -price, "business_upgrade", f"{btype} -> {biz.level + 1}")
    biz.level += 1
    add_xp(user, 40)
    return True, f"⬆️ Улучшено до уровня {biz.level}! Доход ×{LEVEL_INCOME[biz.level]}"


async def collect_user(session: AsyncSession, user: User) -> int:
    """Забираем накопленный доход со всех бизнесов игрока."""
    total, t = 0, now()
    for biz in await get_businesses(session, user.id):
        amount = pending_income(biz)
        if amount > 0:
            biz.last_collect = t
            total += amount
    if total:
        await change_money(session, user, total, "income", "доход с бизнесов")
    return total


async def pay_all_income(session: AsyncSession) -> tuple[int, int]:
    """Крон: начисляем доход всем владельцам бизнесов. Возвращает (игроков, сумма)."""
    bizs = list(await session.scalars(select(Business)))
    per_owner: dict[int, int] = {}
    t = now()
    for biz in bizs:
        amount = pending_income(biz)
        if amount > 0:
            biz.last_collect = t
            per_owner[biz.owner_id] = per_owner.get(biz.owner_id, 0) + amount
    if not per_owner:
        return 0, 0
    users = await session.scalars(select(User).where(User.id.in_(per_owner.keys())))
    total = 0
    for u in users:
        await change_money(session, u, per_owner[u.id], "income", "почасовой доход")
        total += per_owner[u.id]
    return len(per_owner), total


# ───────────────────────── Бонус и лечение ─────────────────────────
async def claim_bonus(session: AsyncSession, user: User) -> tuple[int | None, int]:
    """Ежедневный бонус. Возвращает (награда, стрик) или (None, секунд до следующего)."""
    t = now()
    if user.last_bonus:
        diff = (t - user.last_bonus).total_seconds()
        if diff < BONUS_COOLDOWN:
            return None, int(BONUS_COOLDOWN - diff)
        user.bonus_streak = user.bonus_streak + 1 if diff < BONUS_STREAK_WINDOW else 1
    else:
        user.bonus_streak = 1
    user.last_bonus = t
    reward = BONUS_BASE + BONUS_STEP * (min(user.bonus_streak, BONUS_MAX_STREAK) - 1)
    await change_money(session, user, reward, "bonus", f"стрик {user.bonus_streak}")
    add_xp(user, 10)
    return reward, user.bonus_streak


async def heal(session: AsyncSession, user: User) -> int:
    """Лечимся за деньги (сколько хватает). Возвращает, сколько HP вылечили."""
    missing = MAX_HP - user.hp
    can = min(missing, user.money // HEAL_COST)
    if can <= 0:
        return 0
    await change_money(session, user, -can * HEAL_COST, "heal", f"+{can} HP")
    user.hp += can
    user.last_hp_update = now()
    return can


# ───────────────────────── Глобальные настройки ─────────────────────────
async def load_settings(session: AsyncSession) -> None:
    for row in await session.scalars(select(Setting)):
        if row.key.startswith("income_mult:"):
            try:
                GLOBAL_MULT[row.key.split(":", 1)[1]] = float(row.value)
            except ValueError:
                log.warning("Плохое значение настройки %s", row.key)


async def set_income_mult(session: AsyncSession, btype: str, value: float) -> None:
    key = f"income_mult:{btype}"
    row = await session.get(Setting, key)
    if row:
        row.value = str(value)
    else:
        session.add(Setting(key=key, value=str(value)))
    GLOBAL_MULT[btype] = value


def travel_fare(user: User, key: str) -> int:
    """Стоимость проезда в район: на своей машине — бесплатно."""
    from bot.utils.game_data import LOCATIONS
    return 0 if user.car in CARS else LOCATIONS[key]["cost"]


# ───────────────────────── Работа ─────────────────────────
def job_status(user: User) -> tuple[str, int]:
    """('none'|'working'|'done', секунд до конца смены)."""
    if not user.job_type or not user.job_until:
        return "none", 0
    left = int((user.job_until - now()).total_seconds())
    if left > 0:
        return "working", left + 1
    return "done", 0


async def start_job(session: AsyncSession, user: User, key: str) -> tuple[bool, str]:
    job = JOBS.get(key)
    if not job:
        return False, "Такой работы нет"
    state, _ = job_status(user)
    if state != "none":
        return False, "Сначала закончи текущую смену"
    if user.location != job["location"]:
        return False, "Эта работа в другом районе"
    if user.level < job["min_level"]:
        return False, f"Нужен {job['min_level']} уровень"
    if jail_left(user):
        return False, "Из тюрьмы на работу не ходят"
    user.job_type = key
    user.job_until = now() + timedelta(minutes=job["minutes"])
    return True, f"{job['emoji']} Смена началась! Вернись через {job['minutes']} мин."


async def finish_job(session: AsyncSession, user: User) -> tuple[bool, str, int]:
    state, left = job_status(user)
    if state == "none":
        return False, "Ты сейчас не работаешь", 0
    if state == "working":
        return False, f"Смена ещё идёт — осталось {left // 60} мин {left % 60} с", 0
    job = JOBS[user.job_type]
    pay = random.randint(*job["pay"])
    await change_money(session, user, pay, "job", job["name"])
    levelup = add_xp(user, job["xp"])
    user.job_type = None
    user.job_until = None
    return True, "levelup" if levelup else "ok", pay


# ───────────────────────── Автосалон ─────────────────────────
def car_bonus(user: User) -> float:
    return CARS[user.car]["bonus"] if user.car in CARS else 0.0


async def buy_car(session: AsyncSession, user: User, key: str) -> tuple[bool, str]:
    car = CARS.get(key)
    if not car:
        return False, "Такой машины нет"
    if user.car == key:
        return False, "Эта машина у тебя уже есть"
    if car["elite_only"] and user.location != "elite":
        return False, "Эту машину продают только в Элитном районе"
    trade_in = int(CARS[user.car]["price"] * CAR_RESALE) if user.car in CARS else 0
    cost = car["price"] - trade_in
    if user.money < cost:
        return False, f"Не хватает {fmt(cost - user.money)}$"
    await change_money(session, user, -cost, "car_buy", key)
    user.car = key
    add_xp(user, 30)
    extra = f" (старую сдал в трейд-ин за {fmt(trade_in)}$)" if trade_in else ""
    return True, f"🚗 {car['name']} твоя!{extra}"


async def sell_car(session: AsyncSession, user: User) -> tuple[bool, str]:
    if user.car not in CARS:
        return False, "У тебя нет машины"
    price = int(CARS[user.car]["price"] * CAR_RESALE)
    name = CARS[user.car]["name"]
    await change_money(session, user, price, "car_sell", user.car)
    user.car = None
    return True, f"Продал {name} за {fmt(price)}$"
