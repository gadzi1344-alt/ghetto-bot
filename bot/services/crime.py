# -*- coding: utf-8 -*-
"""Правила криминала: шансы, награды, штрафы, тюрьма, PvP."""
import random
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import User
from bot.services import economy
from bot.utils.game_data import BUSINESSES, CRIMES, FIGHT, LOCATIONS
from bot.utils.helpers import fmt


@dataclass
class CrimeResult:
    success: bool
    title: str
    lines: list[str]
    bg: str
    caption: str = ""
    levelup: bool = False
    extra: dict = field(default_factory=dict)


def solo_chance(user: User, kind: str) -> float:
    cfg, loc = CRIMES[kind], LOCATIONS[user.location]
    p = cfg["chance"] + loc["success"] + min(user.level - 1, 10) * 0.01 + economy.car_bonus(user)
    return max(0.10, min(0.90, p))


def fight_chance(att: User, dfn: User) -> float:
    p = 0.5 + (att.level - dfn.level) * 0.05 + (att.hp - dfn.hp) / 400
    return max(0.15, min(0.85, p))


def reward_range(user: User, kind: str) -> tuple[int, int]:
    lo, hi = CRIMES[kind]["reward"]
    k = LOCATIONS[user.location]["reward"]
    return int(lo * k), int(hi * k)


WIN_TITLES = {"rob": "ОГРАБЛЕНИЕ УДАЛОСЬ", "car": "ТАЧКА УГНАНА", "murder": "ЗАКАЗ ВЫПОЛНЕН"}
FAIL_TITLES = {"rob": "ТЕБЯ СКРУТИЛИ", "car": "СИГНАЛКА ВЫДАЛА ТЕБЯ", "murder": "ВСЁ ПОШЛО ПО ПЛАНУ... НЕ ТВОЕМУ"}
WIN_FLAVOR = {
    "rob": ["Кассир даже не успел нажать тревожную кнопку.", "Быстро зашёл, быстро вышел. Чисто.", "Сумка тяжёлая, ноги лёгкие."],
    "car": ["Ключи в замке — спасибо хозяину.", "Перекупы уже ждут у гаражей.", "Тачка ушла на разборку за хорошие деньги."],
    "murder": ["Работа грязная, оплата — жирная.", "Город сегодня спокойно спит.", "Свидетелей не осталось."],
}
FAIL_FLAVOR = {
    "rob": ["Охранник оказался бывшим боксёром.", "Из-за угла вылетел патруль.", "Камера записала твоё лицо."],
    "car": ["Хозяин выскочил с битой.", "Тачка заглохла прямо у участка.", "Соседи вызвали копов."],
    "murder": ["Цель оказалась не одна.", "Заказчик сдал тебя ментам.", "Подстава. Тебя ждали."],
}


async def run_solo(session: AsyncSession, user: User, kind: str) -> CrimeResult:
    cfg, loc = CRIMES[kind], LOCATIONS[user.location]
    lines: list[str] = [f"Район: {loc['name']}"]
    ok = random.random() < solo_chance(user, kind)

    if ok:
        lo, hi = reward_range(user, kind)
        reward = random.randint(lo, hi)
        await economy.change_money(session, user, reward, f"crime_{kind}", f"{loc['name']}")
        user.crime_score += cfg["score"]
        levelup = economy.add_xp(user, cfg["xp"])
        lines += [f"Добыча: +{fmt(reward)}$", f"Опыт: +{cfg['xp']} XP"]
        caption = (
            f"{cfg['emoji']} <b>{WIN_TITLES[kind]}</b>\n<i>{random.choice(WIN_FLAVOR[kind])}</i>\n\n"
            f"💵 Добыча: <b>+{fmt(reward)}$</b>\n✨ Опыт: +{cfg['xp']} XP"
        )
        return CrimeResult(True, WIN_TITLES[kind], lines, random.choice(["ghetto", "night"]), caption, levelup)

    # ── провал ──
    hp_loss = random.randint(*cfg["hp"])
    lost_biz = None
    if kind == "murder":
        # Ставка — всё имущество: все деньги и один случайный бизнес
        paid = -await economy.change_money(session, user, -user.money, "crime_murder_fail", "потеряно всё")
        bizs = await economy.get_businesses(session, user.id)
        if bizs:
            victim = random.choice(bizs)
            lost_biz = BUSINESSES[victim.type]["name"]
            await session.delete(victim)
    else:
        fine = random.randint(*cfg["fine"])
        paid = -await economy.change_money(session, user, -fine, f"crime_{kind}_fail", "штраф")
    fee = await economy.damage(session, user, hp_loss)
    economy.send_to_jail(user, cfg["jail"])
    economy.add_xp(user, 3)

    lines += [f"Штраф: -{fmt(paid)}$", f"Потеряно HP: -{hp_loss}", f"Тюрьма: {cfg['jail']} мин"]
    cap = (
        f"🚔 <b>{FAIL_TITLES[kind]}</b>\n<i>{random.choice(FAIL_FLAVOR[kind])}</i>\n\n"
        f"💸 Штраф/потери: <b>-{fmt(paid)}$</b>\n❤️ Здоровье: -{hp_loss}\n🔒 Тюрьма: {cfg['jail']} мин"
    )
    if lost_biz:
        lines.append(f"Потерян бизнес: {lost_biz}")
        cap += f"\n🏢 Конфискован бизнес: <b>{lost_biz}</b>"
    if fee is not None:
        lines.append("Ты отключился — больница")
        cap += f"\n🏥 Ты потерял сознание. Больничный счёт: {fmt(fee)}$"
    return CrimeResult(False, FAIL_TITLES[kind], lines, "police", cap)


async def run_fight(session: AsyncSession, att: User, dfn: User) -> CrimeResult:
    """Разборка двух игроков. Победитель забирает часть денег проигравшего."""
    win = random.random() < fight_chance(att, dfn)
    hp_loss = random.randint(*FIGHT["hp"])
    loser = dfn if win else att
    winner = att if win else dfn

    if win:
        want = min(int(dfn.money * FIGHT["steal_pct"]), FIGHT["steal_cap"])
    else:
        want = min(int(att.money * 0.05), 5_000)
    taken = -await economy.change_money(session, loser, -want, "fight_lost", f"vs {winner.nickname}")
    await economy.change_money(session, winner, taken, "fight_won", f"vs {loser.nickname}")
    fee = await economy.damage(session, loser, hp_loss)

    if win:
        att.crime_score += FIGHT["score"]
        levelup = economy.add_xp(att, FIGHT["xp"])
    else:
        levelup = economy.add_xp(att, 5)

    if win:
        title = "РАЗБОРКА ВЫИГРАНА"
        lines = [f"Соперник: {dfn.nickname}", f"Отжал: +{fmt(taken)}$", f"Опыт: +{FIGHT['xp']} XP"]
        cap = (
            f"⚔️ <b>{title}</b>\nТы уложил <b>{dfn.nickname}</b> и забрал <b>{fmt(taken)}$</b>.\n"
            f"✨ Опыт: +{FIGHT['xp']} XP"
        )
    else:
        title = "РАЗБОРКА ПРОИГРАНА"
        lines = [f"Соперник: {dfn.nickname}", f"Потеряно: -{fmt(taken)}$", f"Потеряно HP: -{hp_loss}"]
        cap = (
            f"🤕 <b>{title}</b>\n<b>{dfn.nickname}</b> оказался круче. Ты отдал <b>{fmt(taken)}$</b> "
            f"и потерял {hp_loss} HP."
        )
    if fee is not None and not win:
        cap += f"\n🏥 Ты отключился. Больничный счёт: {fmt(fee)}$"
        lines.append("Больница")
    return CrimeResult(
        win, title, lines, "ghetto" if win else "police", cap, levelup,
        extra={"taken": taken, "hp_loss": hp_loss, "defender_fee": fee if win else None},
    )
