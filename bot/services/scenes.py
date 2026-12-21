# -*- coding: utf-8 -*-
"""
Картинки для ВСЕХ меню и для казино: баннеры разделов, карта города,
слоты, рулетка, карты, машины. Всё рисуется на лету (Pillow), без внешних файлов.
Эмодзи в Pillow не рисуются, поэтому иконки — векторные.
"""
import asyncio
import math
import random

from PIL import Image, ImageDraw

from bot.services.image_gen import (
    GRAY, H, NEON_CYAN, NEON_GREEN, NEON_PINK, NEON_RED, W, WHITE,
    _border, _cached, _city, _font, _glow, _gradient, _neon_text, _panel, _text,
)
from bot.utils.game_data import CARD_NAMES, CARS, LOCATIONS, ROULETTE_ORDER, ROULETTE_RED
from bot.utils.helpers import fmt

GOLD = (255, 215, 90)


def _layer() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    return layer, ImageDraw.Draw(layer)


def _star_pts(cx, cy, r_out, r_in, points=5):
    pts = []
    for i in range(points * 2):
        ang = -math.pi / 2 + i * math.pi / points
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


# ───────────────────────── Иконки разделов (рисуются на прозрачном слое) ─────────────────────────
def _ic_main(d, a):
    d.text((450, 245), "$", font=_font("title", 230), fill=a + (255,), anchor="mm")


def _ic_biz(d, a):
    base = 360
    for x, h in ((300, 150), (400, 210), (500, 120), (590, 170)):
        d.rectangle([x, base - h, x + 70, base], outline=a + (255,), width=5)
        for wy in range(base - h + 18, base - 12, 30):
            for wx in range(x + 12, x + 58, 22):
                d.rectangle([wx, wy, wx + 10, wy + 14], fill=a + (255,))
    d.text((450, 150), "$", font=_font("title", 80), fill=a + (255,), anchor="mm")


def _ic_crime(d, a):
    for i in range(5):
        d.polygon(_star_pts(240 + i * 105, 250, 46, 20), fill=(255, 255, 255, 255) if i < 3 else (90, 90, 120, 255))


def _ic_jail(d, a):
    d.rounded_rectangle([250, 120, 650, 380], radius=18, outline=a + (255,), width=6)
    for x in range(290, 650, 50):
        d.rectangle([x, 120, x + 14, 380], fill=a + (255,))
    d.ellipse([410, 200, 490, 280], fill=(10, 10, 25, 255))


def _ic_fight(d, a):
    d.text((450, 245), "VS", font=_font("title", 200), fill=a + (255,), anchor="mm")
    d.line([(250, 360), (330, 130)], fill=NEON_CYAN + (255,), width=10)
    d.line([(650, 130), (570, 360)], fill=NEON_PINK + (255,), width=10)


def _ic_murder(d, a):
    d.ellipse([360, 120, 540, 300], fill=a + (255,))
    d.rounded_rectangle([395, 270, 505, 350], radius=14, fill=a + (255,))
    for cx in (415, 485):
        d.ellipse([cx - 28, 190, cx + 28, 246], fill=(10, 5, 15, 255))
    d.polygon([(450, 255), (436, 285), (464, 285)], fill=(10, 5, 15, 255))
    for x in range(412, 500, 18):
        d.line([(x, 312), (x, 345)], fill=(10, 5, 15, 255), width=4)


def _ic_hospital(d, a):
    d.rounded_rectangle([385, 110, 515, 310], radius=14, fill=a + (255,))
    d.rounded_rectangle([320, 175, 580, 245], radius=14, fill=a + (255,))
    pts = [(150, 365), (330, 365), (370, 320), (410, 405), (455, 335), (495, 365), (750, 365)]
    d.line(pts, fill=a + (255,), width=7, joint="curve")


def _ic_top(d, a):
    for x, h, n in ((300, 120, "2"), (400, 185, "1"), (500, 85, "3")):
        d.rectangle([x, 370 - h, x + 100, 370], outline=a + (255,), width=6)
        d.text((x + 50, 370 - h + 45), n, font=_font("title", 60), fill=a + (255,), anchor="mm")
    d.polygon(_star_pts(450, 130, 44, 19), fill=a + (255,))


def _ic_bonus(d, a):
    d.rectangle([330, 210, 570, 370], outline=a + (255,), width=6)
    d.rectangle([310, 170, 590, 215], outline=a + (255,), width=6)
    d.rectangle([435, 170, 465, 370], fill=a + (255,))
    d.ellipse([385, 100, 450, 170], outline=a + (255,), width=6)
    d.ellipse([450, 100, 515, 170], outline=a + (255,), width=6)


def _chip(d, cx, cy, r, a):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=a + (255,), width=6)
    d.ellipse([cx - r // 2, cy - r // 2, cx + r // 2, cy + r // 2], outline=a + (255,), width=4)
    for ang in range(0, 360, 45):
        x, y = cx + (r - 6) * math.cos(math.radians(ang)), cy + (r - 6) * math.sin(math.radians(ang))
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=a + (255,))


def _ic_casino(d, a):
    _chip(d, 340, 270, 80, a)
    _chip(d, 470, 230, 80, NEON_CYAN)
    _chip(d, 580, 290, 80, NEON_GREEN)


def _ic_slots(d, a):
    for i, sym in enumerate(("7", "7", "7")):
        x = 280 + i * 125
        d.rounded_rectangle([x, 160, x + 105, 330], radius=14, outline=a + (255,), width=6)
        d.text((x + 52, 245), sym, font=_font("title", 100), fill=NEON_RED + (255,), anchor="mm")


def _ic_roulette(d, a):
    _wheel(d, 450, 245, 125, None)


def _ic_hl(d, a):
    for x, y, rank in ((300, 170, "A"), (470, 140, "K")):
        d.rounded_rectangle([x, y, x + 140, y + 200], radius=14, outline=a + (255,), width=6)
        d.text((x + 70, y + 100), rank, font=_font("title", 90), fill=a + (255,), anchor="mm")


def _car_shape(d, cx, cy, s, a, fill=(14, 12, 30, 255)):
    """Силуэт машины. cx,cy — центр низа кузова, s — масштаб (1.0 ≈ 460px шириной)."""
    def P(x, y):
        return (cx + x * s, cy + y * s)
    body = [P(-230, 0), P(-215, -55), P(-130, -68), P(-75, -125), P(85, -125), P(150, -68), P(215, -55), P(232, 0)]
    d.polygon(body, fill=fill, outline=a + (255,))
    d.line(body + [body[0]], fill=a + (255,), width=max(3, int(6 * s)))
    d.polygon([P(-60, -112), P(-98, -72), P(-8, -72), P(-8, -112)], outline=a + (255,), fill=(40, 60, 90, 255))
    d.polygon([P(8, -112), P(8, -72), P(118, -72), P(75, -112)], outline=a + (255,), fill=(40, 60, 90, 255))
    for wx in (-135, 135):
        d.ellipse([P(wx - 42, -42)[0], P(wx, -42)[1], P(wx + 42, 42)[0], P(wx, 42)[1]], fill=(8, 8, 16, 255), outline=a + (255,), width=max(3, int(6 * s)))
        d.ellipse([P(wx - 14, -14)[0], P(wx, -14)[1], P(wx + 14, 14)[0], P(wx, 14)[1]], fill=a + (255,))


def _ic_salon(d, a):
    _car_shape(d, 450, 320, 1.0, a)
    d.line([(160, 372), (740, 372)], fill=a + (200,), width=4)


def _ic_jobs(d, a):
    for x, y, w in ((300, 320, 110), (420, 320, 110), (360, 235, 110), (500, 320, 100)):
        d.rectangle([x, y, x + w, y + 80], outline=a + (255,), width=6)
        d.line([(x, y), (x + w, y + 80)], fill=a + (255,), width=4)
        d.line([(x + w, y), (x, y + 80)], fill=a + (255,), width=4)
    d.arc([385, 120, 515, 230], 180, 360, fill=a + (255,), width=10)   # каска
    d.rectangle([370, 175, 530, 190], fill=a + (255,))


def _ic_admin(d, a):
    d.polygon([(450, 100), (590, 150), (580, 280), (450, 385), (320, 280), (310, 150)], outline=a + (255,), width=7)
    d.line([(385, 245), (435, 295), (525, 190)], fill=a + (255,), width=12, joint="curve")


def _ic_welcome(d, a):
    _ic_main(d, a)


# kind -> (accent, фон, иконка)
SCENES = {
    "welcome":  (NEON_PINK, "city", _ic_welcome),
    "main":     (NEON_PINK, "city", _ic_main),
    "biz":      ((255, 205, 60), "city", _ic_biz),
    "crime":    (NEON_RED, "police", _ic_crime),
    "jail":     ((120, 160, 255), "night", _ic_jail),
    "fight":    ((255, 140, 40), "ghetto", _ic_fight),
    "murder":   ((235, 235, 245), "police", _ic_murder),
    "hospital": (NEON_GREEN, "dark", _ic_hospital),
    "top":      ((255, 205, 60), "night", _ic_top),
    "bonus":    (NEON_PINK, "dark", _ic_bonus),
    "casino":   ((190, 90, 255), "dark", _ic_casino),
    "slots":    ((255, 205, 60), "dark", _ic_slots),
    "roulette": (NEON_RED, "dark", _ic_roulette),
    "hl":       (NEON_CYAN, "dark", _ic_hl),
    "salon":    (NEON_CYAN, "night", _ic_salon),
    "jobs":     ((255, 170, 50), "ghetto", _ic_jobs),
    "admin":    (NEON_GREEN, "dark", _ic_admin),
}


def _scene_bg(style: str, accent) -> Image.Image:
    rng = random.Random(5)
    tint = tuple(int(c * 0.16) for c in accent)
    if style == "police":
        from bot.services.image_gen import _bg_police
        return _bg_police(rng)
    if style == "ghetto":
        from bot.services.image_gen import _bg_ghetto
        return _bg_ghetto(rng)
    if style == "night":
        from bot.services.image_gen import _bg_night
        return _bg_night(rng)
    img = _gradient((8, 8, 22), (14 + tint[0], 10 + tint[1], 30 + tint[2]))
    if style == "city":
        _city(img, rng, 500, (16, 12, 34), accent, 0.07)
    return img


def _draw_scene(kind: str, title: str, subtitle: str) -> Image.Image:
    accent, style, icon = SCENES.get(kind, SCENES["main"])
    img = _scene_bg(style, accent)
    _panel(img, (30, 30, W - 30, H - 30), alpha=110, radius=26)
    _border(img, accent)
    layer, d = _layer()
    icon(d, accent)
    _glow(img, layer, 9, passes=1)
    _neon_text(img, (W // 2, 78), title, _font("title", 62 if len(title) <= 16 else 46), accent, anchor="mm", radius=9)
    if subtitle:
        _panel(img, (70, 410, W - 70, 462), alpha=150, radius=16)
        _text(img, (W // 2, 436), subtitle, _font("body", 25), GOLD, anchor="mm")
    return img


# ───────────────────────── Карта города ─────────────────────────
DISTRICT_RECTS = {
    "center":     (50, 100, 440, 272),
    "elite":      (460, 100, 850, 272),
    "ghetto":     (50, 296, 440, 468),
    "industrial": (460, 296, 850, 468),
}
DISTRICT_COLORS = {"ghetto": (255, 150, 50), "center": NEON_CYAN, "industrial": (200, 255, 80), "elite": NEON_PINK}


def _draw_city_map(current: str, level: int) -> Image.Image:
    rng = random.Random(21)
    img = _gradient((6, 6, 18), (14, 10, 34))
    d = ImageDraw.Draw(img)
    # дороги
    d.rectangle([0, 272, W, 296], fill=(30, 30, 46, 255))
    d.rectangle([440, 90, 460, H - 20], fill=(30, 30, 46, 255))
    for x in range(10, W, 40):
        d.line([(x, 284), (x + 20, 284)], fill=(120, 120, 80, 255), width=2)
    _panel(img, (30, 30, W - 30, H - 30), alpha=60, radius=26)
    for key, (x0, y0, x1, y1) in DISTRICT_RECTS.items():
        col = DISTRICT_COLORS[key]
        here = key == current
        layer, dd = _layer()
        dd.rounded_rectangle([x0, y0, x1, y1], radius=18, fill=tuple(int(c * (0.30 if here else 0.12)) for c in col) + (255,),
                             outline=col + ((255 if here else 150),), width=5 if here else 3)
        # домики
        bx = x0 + 18
        while bx < x1 - 60:
            bw, bh = rng.randint(30, 52), rng.randint(30, 80)
            dd.rectangle([bx, y1 - 14 - bh, bx + bw, y1 - 14], outline=col + (180,), width=3)
            bx += bw + rng.randint(8, 20)
        _glow(img, layer, 7 if here else 4, passes=1 if here else 0)
        loc = LOCATIONS[key]
        _text(img, (x0 + 18, y0 + 14), loc["name"].upper(), _font("body", 30), col)
        if level < loc["min_level"]:
            _text(img, (x1 - 16, y0 + 18), f"ур. {loc['min_level']}+", _font("body", 22), GRAY, anchor="ra")
        if here:  # маркер «ты здесь»
            cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 + 10
            layer, dd = _layer()
            dd.ellipse([cx - 22, cy - 50, cx + 22, cy - 6], fill=NEON_RED + (255,))
            dd.polygon([(cx - 16, cy - 20), (cx + 16, cy - 20), (cx, cy + 14)], fill=NEON_RED + (255,))
            dd.ellipse([cx - 8, cy - 36, cx + 8, cy - 20], fill=(255, 255, 255, 255))
            _glow(img, layer, 8)
            _text(img, (cx, cy + 34), "ТЫ ЗДЕСЬ", _font("body", 22), WHITE, anchor="mm")
    _neon_text(img, (W // 2, 58), "КАРТА ГОРОДА", _font("title", 50), NEON_CYAN, anchor="mm", radius=8)
    _border(img, NEON_CYAN)
    return img


# ───────────────────────── Слоты ─────────────────────────
def _symbol(img, sym: str, cx: int, cy: int) -> None:
    layer, d = _layer()
    if sym == "cherry":
        d.line([(cx - 16, cy + 8), (cx, cy - 40)], fill=(80, 200, 80, 255), width=5)
        d.line([(cx + 18, cy + 12), (cx, cy - 40)], fill=(80, 200, 80, 255), width=5)
        d.ellipse([cx - 40, cy - 2, cx - 4, cy + 34], fill=(255, 50, 70, 255))
        d.ellipse([cx + 2, cy + 4, cx + 38, cy + 40], fill=(255, 50, 70, 255))
        d.ellipse([cx, cy - 52, cx + 30, cy - 36], fill=(80, 220, 90, 255))
    elif sym == "lemon":
        d.ellipse([cx - 46, cy - 30, cx + 46, cy + 30], fill=(255, 230, 60, 255), outline=(255, 250, 160, 255), width=3)
        d.ellipse([cx + 36, cy - 8, cx + 56, cy + 8], fill=(255, 230, 60, 255))
        d.ellipse([cx - 56, cy - 8, cx - 36, cy + 8], fill=(255, 230, 60, 255))
        d.arc([cx - 24, cy - 16, cx + 24, cy + 16], 200, 340, fill=(200, 170, 20, 255), width=3)
    elif sym == "bell":
        d.pieslice([cx - 38, cy - 48, cx + 38, cy + 28], 180, 360, fill=(255, 205, 60, 255))
        d.polygon([(cx - 38, cy - 10), (cx + 38, cy - 10), (cx + 52, cy + 32), (cx - 52, cy + 32)], fill=(255, 205, 60, 255))
        d.ellipse([cx - 11, cy + 26, cx + 11, cy + 48], fill=(255, 235, 150, 255))
        d.ellipse([cx - 8, cy - 58, cx + 8, cy - 42], fill=(255, 235, 150, 255))
    elif sym == "star":
        d.polygon(_star_pts(cx, cy + 4, 52, 23), fill=(255, 240, 90, 255), outline=(255, 255, 200, 255))
    elif sym == "diamond":
        d.polygon([(cx - 48, cy - 14), (cx - 24, cy - 42), (cx + 24, cy - 42), (cx + 48, cy - 14), (cx, cy + 46)], fill=(70, 230, 255, 255), outline=(220, 255, 255, 255))
        d.line([(cx - 48, cy - 14), (cx + 48, cy - 14)], fill=(220, 255, 255, 255), width=3)
        d.line([(cx - 14, cy - 14), (cx, cy - 42), (cx + 14, cy - 14), (cx, cy + 46)], fill=(220, 255, 255, 200), width=2)
    else:  # seven
        d.text((cx, cy + 2), "7", font=_font("title", 120), fill=(255, 55, 70, 255), anchor="mm")
    _glow(img, layer, 6, passes=1)


def _draw_slots(reels, title, lines, win) -> Image.Image:
    img = _gradient((16, 6, 30), (44, 10, 52))
    _city(img, random.Random(9), 500, (22, 10, 36), (255, 215, 90), 0.06)
    _panel(img, (30, 30, W - 30, H - 30), alpha=110, radius=26)
    color = NEON_GREEN if win else NEON_RED
    _border(img, (255, 205, 60))
    _neon_text(img, (W // 2, 66), title, _font("title", 54), color, anchor="mm", radius=9)
    for i, sym in enumerate(reels):
        cx = 220 + i * 230
        layer, d = _layer()
        d.rounded_rectangle([cx - 100, 125, cx + 100, 335], radius=20, fill=(10, 8, 22, 255), outline=(255, 205, 60, 255), width=6)
        _glow(img, layer, 7, passes=1)
        _symbol(img, sym, cx, 232)
    y = 372
    for line in lines[:2]:
        _text(img, (W // 2, y), line, _font("body", 30), WHITE, anchor="mm")
        y += 44
    return img


# ───────────────────────── Рулетка ─────────────────────────
def _roulette_color(n: int):
    return (30, 190, 80) if n == 0 else ((220, 40, 55) if n in ROULETTE_RED else (28, 28, 40))


def _wheel(d, cx, cy, r, result):
    seg = 360 / 37
    for i, n in enumerate(ROULETTE_ORDER):
        a0 = -90 - seg / 2 + i * seg
        d.pieslice([cx - r, cy - r, cx + r, cy + r], a0, a0 + seg, fill=_roulette_color(n) + (255,), outline=(255, 215, 90, 255), width=2)
    d.ellipse([cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55], fill=(12, 10, 24, 255), outline=(255, 215, 90, 255), width=4)
    if result is not None:
        i = ROULETTE_ORDER.index(result)
        ang = math.radians(-90 + i * seg)
        bx, by = cx + r * 0.78 * math.cos(ang), cy + r * 0.78 * math.sin(ang)
        d.ellipse([bx - 11, by - 11, bx + 11, by + 11], fill=(255, 255, 255, 255), outline=(255, 215, 90, 255), width=3)


def _draw_roulette(number, title, lines, win) -> Image.Image:
    img = _gradient((16, 6, 30), (30, 8, 40))
    _panel(img, (30, 30, W - 30, H - 30), alpha=110, radius=26)
    _border(img, (255, 205, 60))
    layer, d = _layer()
    _wheel(d, 270, 270, 190, number)
    _glow(img, layer, 6, passes=1)
    col = _roulette_color(number)
    layer, d = _layer()
    d.ellipse([480, 70, 640, 230], fill=col + (255,), outline=(255, 215, 90, 255), width=6)
    d.text((560, 150), str(number), font=_font("title", 90), fill=(255, 255, 255, 255), anchor="mm")
    _glow(img, layer, 6, passes=1)
    name = "ЗЕРО" if number == 0 else ("КРАСНОЕ" if number in ROULETTE_RED else "ЧЁРНОЕ")
    _text(img, (680, 150), name, _font("body", 30), WHITE, anchor="lm")
    _neon_text(img, (660, 280), title, _font("title", 40 if len(title) > 14 else 48), NEON_GREEN if win else NEON_RED, anchor="mm", radius=8)
    y = 345
    for line in lines[:3]:
        _text(img, (660, y), line, _font("body", 26), WHITE, anchor="mm")
        y += 40
    return img


# ───────────────────────── Карты «Больше или меньше» ─────────────────────────
def _card(img, x, y, rank: int | None, tint=(255, 255, 255)):
    layer, d = _layer()
    d.rounded_rectangle([x, y, x + 210, y + 290], radius=22, fill=(245, 245, 250, 255) if rank else (30, 20, 60, 255),
                        outline=(255, 215, 90, 255), width=6)
    if rank:
        label = CARD_NAMES.get(rank, str(rank))
        red = rank % 2 == 0
        d.text((x + 105, y + 145), label, font=_font("title", 130), fill=(210, 30, 50, 255) if red else (20, 20, 40, 255), anchor="mm")
        d.text((x + 24, y + 22), label, font=_font("body", 34), fill=(210, 30, 50, 255) if red else (20, 20, 40, 255))
    else:
        d.text((x + 105, y + 145), "?", font=_font("title", 150), fill=(255, 215, 90, 255), anchor="mm")
    _glow(img, layer, 6, passes=1)


def _draw_cards(left, right, title, lines, state) -> Image.Image:
    img = _gradient((10, 18, 34), (8, 40, 50))
    _panel(img, (30, 30, W - 30, H - 30), alpha=110, radius=26)
    color = {"win": NEON_GREEN, "lose": NEON_RED}.get(state, NEON_CYAN)
    _border(img, color)
    _neon_text(img, (W // 2, 62), title, _font("title", 50), color, anchor="mm", radius=9)
    _card(img, 170, 110, left)
    _card(img, 520, 110, right)
    _text(img, (450, 255), "VS", _font("title", 54), GOLD, anchor="mm")
    y = 428
    for line in lines[:2]:
        _text(img, (W // 2, y), line, _font("body", 27), WHITE, anchor="mm")
        y += 38
    return img


# ───────────────────────── Карточка машины ─────────────────────────
def _draw_car_card(name, price_line, bonus_line, accent, status) -> Image.Image:
    img = _gradient((8, 8, 22), (20, 14, 40))
    _city(img, random.Random(3), 500, (14, 12, 30), accent, 0.06)
    _panel(img, (30, 30, W - 30, H - 30), alpha=110, radius=26)
    _border(img, accent)
    _neon_text(img, (W // 2, 82), name.upper(), _font("title", 56 if len(name) < 14 else 44), accent, anchor="mm", radius=9)
    layer, d = _layer()
    _car_shape(d, 450, 300, 1.0, accent)
    d.line([(150, 350), (750, 350)], fill=accent + (180,), width=4)
    _glow(img, layer, 8, passes=1)
    _text(img, (W // 2, 392), bonus_line, _font("body", 30), NEON_GREEN, anchor="mm")
    _panel(img, (80, 412, W - 80, 464), alpha=150, radius=16)
    _text(img, (W // 2, 438), f"{price_line} · {status}", _font("body", 24), GOLD, anchor="mm")
    return img


# ───────────────────────── Публичный API ─────────────────────────
async def render_scene(kind: str, title: str, subtitle: str = "") -> bytes:
    return await asyncio.to_thread(_cached, ["scene", kind, title, subtitle], lambda: _draw_scene(kind, title, subtitle))


async def render_city_map(current: str, level: int) -> bytes:
    return await asyncio.to_thread(_cached, ["citymap", current, level], lambda: _draw_city_map(current, level))


async def render_slots(reels: list[str], title: str, lines: list[str], win: bool) -> bytes:
    args = (list(reels), title, list(lines), bool(win))
    return await asyncio.to_thread(_cached, ["slots", *args], lambda: _draw_slots(*args))


async def render_roulette(number: int, title: str, lines: list[str], win: bool) -> bytes:
    args = (int(number), title, list(lines), bool(win))
    return await asyncio.to_thread(_cached, ["roulette", *args], lambda: _draw_roulette(*args))


async def render_cards(left: int | None, right: int | None, title: str, lines: list[str], state: str = "idle") -> bytes:
    args = (left, right, title, list(lines), state)
    return await asyncio.to_thread(_cached, ["cards", *args], lambda: _draw_cards(*args))


async def render_car(key: str, status: str) -> bytes:
    car = CARS[key]
    args = (car["name"], f"{fmt(car['price'])}$", f"+{round(car['bonus'] * 100)}% к шансу дел · проезд бесплатно", tuple(car["accent"]), status)
    return await asyncio.to_thread(_cached, ["car", *args], lambda: _draw_car_card(*args))
