# -*- coding: utf-8 -*-
"""
Генерация карточек на лету (Pillow). Стиль: тёмный город + неон + граффити-шрифт.
Готовые картинки кешируются в /tmp (по хешу параметров).
"""
import asyncio
import hashlib
import json
import logging
import random
import tempfile
import time
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from bot.utils.helpers import fmt

log = logging.getLogger(__name__)

W, H = 900, 500
FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
CACHE_DIR = Path(tempfile.gettempdir()) / "ghetto_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

NEON_PINK = (255, 45, 170)
NEON_CYAN = (0, 235, 255)
NEON_GREEN = (80, 255, 120)
NEON_RED = (255, 60, 70)
WHITE = (240, 240, 250)
GRAY = (150, 150, 175)

_FONT_FILES = {"title": "graffiti.ttf", "body": "body.ttf"}
_FALLBACKS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]


@lru_cache(maxsize=64)
def _font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    """Шрифт из assets/fonts (кириллица), иначе системный запасной."""
    candidates = [str(FONT_DIR / _FONT_FILES[kind])] + _FALLBACKS
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    log.warning("Шрифты не найдены, используется стандартный")
    return ImageFont.load_default(size)


# ───────────────────────── Примитивы ─────────────────────────
def _gradient(top: tuple, bottom: tuple) -> Image.Image:
    img = Image.new("RGB", (W, H), top)
    d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * k) for i in range(3)))
    return img.convert("RGBA")


def _city(img: Image.Image, rng: random.Random, base_y: int, color: tuple, win: tuple, density: float) -> None:
    d = ImageDraw.Draw(img)
    x = -20
    while x < W:
        w, h = rng.randint(60, 130), rng.randint(90, 250)
        d.rectangle([x, base_y - h, x + w, base_y], fill=color)
        for wy in range(base_y - h + 14, base_y - 10, 24):
            for wx in range(x + 10, x + w - 14, 20):
                if rng.random() < density:
                    d.rectangle([wx, wy, wx + 8, wy + 12], fill=win)
        x += w + rng.randint(0, 12)
    d.rectangle([0, base_y, W, H], fill=color)


def _glow(img: Image.Image, layer: Image.Image, radius: int, passes: int = 2) -> None:
    blurred = layer.filter(ImageFilter.GaussianBlur(radius))
    for _ in range(passes):
        img.alpha_composite(blurred)
    img.alpha_composite(layer)


def _neon_text(img, xy, text, font, color, anchor="la", radius=9) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, text, font=font, fill=color + (255,), anchor=anchor)
    _glow(img, layer, radius)


def _text(img, xy, text, font, color=WHITE, anchor="la") -> None:
    d = ImageDraw.Draw(img)
    d.text((xy[0] + 2, xy[1] + 2), text, font=font, fill=(0, 0, 0, 200), anchor=anchor)
    d.text(xy, text, font=font, fill=color, anchor=anchor)


def _panel(img, box, alpha=150, radius=22) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(box, radius=radius, fill=(5, 5, 15, alpha))
    img.alpha_composite(layer)


def _border(img, color, inset=14) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(
        [inset, inset, W - inset, H - inset], radius=28, outline=color + (255,), width=4
    )
    _glow(img, layer, 8)


def _bar(img, box, frac, color) -> None:
    x0, y0, x1, y1 = box
    d = ImageDraw.Draw(img)
    r = (y1 - y0) // 2
    d.rounded_rectangle(box, radius=r, fill=(30, 30, 50, 255), outline=(70, 70, 100, 255), width=2)
    frac = max(0.0, min(1.0, frac))
    if frac > 0:
        fx = x0 + max(2 * r, int((x1 - x0) * frac))
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle([x0, y0, fx, y1], radius=r, fill=color + (255,))
        _glow(img, layer, 6, passes=1)


# ───────────────────────── Фоны для карточки преступления ─────────────────────────
def _bg_ghetto(rng) -> Image.Image:
    img = _gradient((40, 18, 30), (120, 55, 35))
    _city(img, rng, 410, (20, 14, 22), (255, 190, 80), 0.18)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 26):  # забор
        d.line([(x, 410), (x + 13, 460)], fill=(60, 55, 70), width=2)
        d.line([(x + 13, 410), (x, 460)], fill=(60, 55, 70), width=2)
    return img


def _bg_night(rng) -> Image.Image:
    img = _gradient((5, 8, 30), (25, 25, 70))
    d = ImageDraw.Draw(img)
    for _ in range(70):
        x, y = rng.randint(0, W), rng.randint(0, 220)
        d.ellipse([x, y, x + 2, y + 2], fill=(220, 220, 255, 255))
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([720, 50, 800, 130], fill=(235, 235, 255, 255))
    _glow(img, layer, 14, passes=1)
    _city(img, rng, 420, (10, 10, 24), (90, 200, 255), 0.22)
    return img


def _bg_police(rng) -> Image.Image:
    img = _gradient((8, 8, 25), (20, 15, 40))
    for color, pts in (
        ((255, 30, 40, 70), [(0, 0), (330, 0), (620, H), (0, H)]),
        ((30, 90, 255, 70), [(W, 0), (W - 330, 0), (W - 620, H), (W, H)]),
    ):
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).polygon(pts, fill=color)
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(12)))
    _city(img, rng, 430, (10, 8, 18), (255, 220, 120), 0.10)
    for x0, c in ((40, (255, 40, 50)), (W - 140, (40, 100, 255))):
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle([x0, 24, x0 + 100, 44], radius=8, fill=c + (255,))
        _glow(img, layer, 12)
    return img


_BACKGROUNDS = {"ghetto": _bg_ghetto, "night": _bg_night, "police": _bg_police}


# ───────────────────────── Карточки ─────────────────────────
def _draw_profile(nick, money, hp, max_hp, level, xp, xp_lo, xp_hi, location, top_biz) -> Image.Image:
    rng = random.Random(7)
    img = _gradient((10, 8, 28), (36, 10, 50))
    _city(img, rng, 500, (16, 12, 34), (255, 200, 90), 0.08)
    _panel(img, (30, 30, W - 30, H - 30), alpha=120, radius=26)
    _border(img, NEON_PINK)

    # Аватар-заглушка: кольцо + первая буква ника
    cx, cy, r = 150, 175, 85
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r], outline=NEON_CYAN + (255,), width=6)
    _glow(img, layer, 9)
    ImageDraw.Draw(img).ellipse([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], fill=(24, 20, 56, 255))
    _neon_text(img, (cx, cy + 6), nick[:1].upper(), _font("title", 110), NEON_PINK, anchor="mm", radius=8)
    _text(img, (cx, cy + r + 36), f"УРОВЕНЬ {level}", _font("body", 28), NEON_CYAN, anchor="mm")

    x = 290
    _neon_text(img, (x, 62), nick, _font("title", 60), NEON_CYAN, radius=8)
    _text(img, (x, 138), f"Район: {location}", _font("body", 26), GRAY)
    _neon_text(img, (x, 180), f"$ {fmt(money)}", _font("body", 56), NEON_GREEN, radius=7)

    _text(img, (x, 262), f"HP  {hp}/{max_hp}", _font("body", 24), WHITE)
    _bar(img, (x, 292, W - 60, 320), hp / max_hp, NEON_RED)
    span = max(1, xp_hi - xp_lo)
    _text(img, (x, 336), f"XP  {xp - xp_lo}/{span}", _font("body", 24), WHITE)
    _bar(img, (x, 366, W - 60, 394), (xp - xp_lo) / span, NEON_PINK)

    _panel(img, (x - 10, 418, W - 50, 470), alpha=140, radius=16)
    _text(img, (x + 6, 444), top_biz or "Бизнесов пока нет — пора вкладываться", _font("body", 24), (255, 215, 90), anchor="lm")
    return img


def _draw_business(name, level, income, status, accent, owned) -> Image.Image:
    rng = random.Random(11)
    tint = tuple(int(c * 0.18) for c in accent)
    img = _gradient((8, 8, 22), (14 + tint[0], 10 + tint[1], 30 + tint[2]))
    _city(img, rng, 500, (14, 12, 30), accent, 0.07)
    _panel(img, (30, 30, W - 30, H - 30), alpha=120, radius=26)
    _border(img, accent)

    _neon_text(img, (W // 2, 105), name.upper(), _font("title", 84), accent, anchor="mm", radius=10)
    # Уровень: 3 кружка
    for i in range(3):
        cx = W // 2 - 80 + i * 80
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        dd = ImageDraw.Draw(layer)
        if owned and i < level:
            dd.ellipse([cx - 26, 215 - 26, cx + 26, 215 + 26], fill=accent + (255,))
            _glow(img, layer, 8, passes=1)
        else:
            dd.ellipse([cx - 26, 215 - 26, cx + 26, 215 + 26], outline=(90, 90, 120, 255), width=4)
            img.alpha_composite(layer)
    _text(img, (W // 2, 270), f"УРОВЕНЬ {level}" if owned else "НЕ КУПЛЕН", _font("body", 30), WHITE, anchor="mm")
    _neon_text(img, (W // 2, 340), f"+{fmt(income)}$ / час", _font("body", 54), NEON_GREEN, anchor="mm", radius=7)
    _panel(img, (80, 394, W - 80, 456), alpha=150, radius=18)
    _text(img, (W // 2, 425), status, _font("body", 26), (255, 215, 90), anchor="mm")
    return img


def _draw_crime(bg, title, lines, success, seed) -> Image.Image:
    img = _BACKGROUNDS.get(bg, _bg_ghetto)(random.Random(seed))
    color = NEON_GREEN if success else NEON_RED
    _panel(img, (50, 150, W - 50, H - 50), alpha=165, radius=26)
    _border(img, color)
    _neon_text(img, (W // 2, 80), title, _font("title", 58 if len(title) < 22 else 44), color, anchor="mm", radius=10)
    y = 200
    for line in lines[:6]:
        _text(img, (W // 2, y), line, _font("body", 32), WHITE, anchor="mm")
        y += 50
    return img


# ───────────────────────── Кеш и публичный API ─────────────────────────
def _cached(key_parts: list, draw_fn) -> bytes:
    key = hashlib.sha1(json.dumps(key_parts, ensure_ascii=False, default=str).encode()).hexdigest()
    path = CACHE_DIR / f"{key}.jpg"
    if path.exists():
        path.touch()
        return path.read_bytes()
    img = draw_fn().convert("RGB")
    img.save(path, "JPEG", quality=88)
    return path.read_bytes()


async def render_profile(nick, money, hp, max_hp, level, xp, xp_lo, xp_hi, location, top_biz) -> bytes:
    args = (nick, money, hp, max_hp, level, xp, xp_lo, xp_hi, location, top_biz)
    return await asyncio.to_thread(_cached, ["profile", *args], lambda: _draw_profile(*args))


async def render_business(name, level, income, status, accent, owned) -> bytes:
    args = (name, level, int(income), status, tuple(accent), bool(owned))
    return await asyncio.to_thread(_cached, ["business", *args], lambda: _draw_business(*args))


async def render_crime(title, lines, success, bg=None) -> bytes:
    bg = bg or random.choice(list(_BACKGROUNDS))
    seed = random.randint(0, 5)
    args = (bg, title, list(lines), bool(success), seed)
    return await asyncio.to_thread(_cached, ["crime", *args], lambda: _draw_crime(*args))


def cleanup_cache(max_age_hours: float = 24, max_files: int = 800) -> int:
    """Удаляем старые картинки из кеша (вызывается планировщиком)."""
    files = sorted(CACHE_DIR.glob("*.jpg"), key=lambda p: p.stat().st_mtime)
    limit = time.time() - max_age_hours * 3600
    removed = 0
    for i, p in enumerate(files):
        if p.stat().st_mtime < limit or i < len(files) - max_files:
            try:
                p.unlink()
                removed += 1
            except OSError:
                pass
    return removed
