# -*- coding: utf-8 -*-
"""Мини-апп: раздаёт страницу и API в одном процессе с ботом."""
import asyncio, hashlib, hmac, json, os, time
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import web
from sqlalchemy import func, select

from bot.config import BOT_TOKEN
from bot.database.models import Transaction, User
from bot.database.session import SessionLocal
from bot.handlers.top import _ranking
from bot.services import economy
from bot.utils.game_data import CARS, LOCATIONS, MAX_HP, REF_BONUS_FRIEND, REF_BONUS_INVITER

HERE = Path(__file__).parent
FONTS = HERE.parent / "assets" / "fonts"
LOCK = asyncio.Lock()  # чтобы двойные нажатия не начислили деньги дважды


def check_init_data(raw: str) -> int | None:
    """Проверяем подпись Telegram и возвращаем ID игрока."""
    try:
        data = dict(parse_qsl(raw))
        got = data.pop("hash")
        check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        good = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(good, got) or time.time() - int(data["auth_date"]) > 86400:
            return None
        return int(json.loads(data["user"])["id"])
    except (KeyError, ValueError, TypeError):
        return None


async def state(session, user, bot_name: str) -> dict:
    bizs = await economy.get_businesses(session, user.id)
    tops = {}
    for tab in ("money", "biz", "crime"):
        rows = await _ranking(session, tab)
        tops[tab] = {
            "place": next((i + 1 for i, (u, _) in enumerate(rows) if u.id == user.id), None),
            "list": [{"nick": u.nickname, "level": u.level, "value": int(v), "me": u.id == user.id}
                     for u, v in rows[:20]],
        }
    friends = list(await session.scalars(
        select(User).where(User.referrer_id == user.id).order_by(User.id.desc())))
    earned = await session.scalar(select(func.coalesce(func.sum(Transaction.amount), 0)).where(
        Transaction.user_id == user.id, Transaction.type == "referral"))
    lo, hi = economy.xp_bounds(user.level)
    return {
        "nick": user.nickname, "level": user.level, "money": user.money,
        "hp": user.hp, "maxHp": MAX_HP, "xp": user.xp - lo, "xpNeed": hi - lo,
        "place": LOCATIONS[user.location]["name"],
        "car": CARS[user.car]["name"] if user.car in CARS else None,
        "crime": user.crime_score, "streak": user.bonus_streak,
        "bizCount": len(bizs),
        "income": int(sum(economy.income_per_hour(b.type, b.level) for b in bizs)),
        "pending": sum(economy.pending_income(b) for b in bizs),
        "tops": tops,
        "ref": {"link": f"https://t.me/{bot_name}?start=ref_{user.tg_id}",
                "friends": [{"nick": f.nickname, "level": f.level} for f in friends[:30]],
                "count": len(friends), "earned": earned,
                "inviter": REF_BONUS_INVITER, "friend": REF_BONUS_FRIEND},
    }


async def api(request: web.Request) -> web.Response:
    tg_id = check_init_data(request.headers.get("X-Init-Data", ""))
    if tg_id is None:
        return web.json_response({"error": "Открой приложение заново из бота."}, status=401)
    action = request.match_info["action"]
    async with LOCK, SessionLocal() as session:
        user = await economy.get_user(session, tg_id)
        if user is None:
            return web.json_response({"error": "Сначала зарегистрируйся в боте: /start"}, status=404)
        if user.is_banned:
            return web.json_response({"error": "Ты забанен администрацией."}, status=403)
        economy.apply_regen(user)
        note = None
        if request.method == "POST" and action == "bonus":
            reward, _ = await economy.claim_bonus(session, user)
            note = f"Бонус получен: +{reward}$" if reward else "Бонус уже получен, загляни позже"
        elif request.method == "POST" and action == "collect":
            got = await economy.collect_user(session, user)
            note = f"Собрано: +{got}$" if got else "Пока нечего собирать"
        await session.flush()
        data = await state(session, user, request.app["bot_name"])
        await session.commit()
    return web.json_response({**data, "note": note})


async def start_web(bot_name: str) -> web.AppRunner:
    app = web.Application()
    app["bot_name"] = bot_name
    app.router.add_get("/", lambda r: web.FileResponse(HERE / "index.html"))
    app.router.add_static("/fonts", FONTS)
    app.router.add_route("*", "/api/{action}", api)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "8080"))).start()
    return runner
