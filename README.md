# 🔫 Ghetto Bot — текстовая GTA / гетто-экономика (Telegram)

aiogram 3 · SQLAlchemy 2 (async) + SQLite · Pillow · APScheduler · Railway

## Структура
```
bot/
├── main.py              # запуск, middlewares, планировщик
├── config.py            # BOT_TOKEN, ADMIN_IDS, DB_PATH (+ запрос токена в консоли)
├── database/            # models.py, session.py
├── handlers/            # start, profile, business, crime, city, hospital, top, admin
├── services/            # economy.py, crime.py, image_gen.py, scheduler.py
├── keyboards/menus.py
├── utils/               # game_data.py (баланс), helpers, ui, middlewares
└── assets/fonts/        # graffiti.ttf (Rubik Spray Paint), body.ttf (Russo One) — OFL
Procfile · nixpacks.toml · requirements.txt · .env.example
```
Весь баланс (цены, шансы, награды, кулдауны) — в `bot/utils/game_data.py`.

## Локальный запуск
```
pip install -r requirements.txt
python -m bot.main
```
Если токена нет — бот спросит токен и ID админа в консоли и сохранит в `.env`.

## Деплой на Railway
1. Залей проект в GitHub (папка `bot/`, `Procfile`, `requirements.txt`, `nixpacks.toml` — в корне репозитория).
2. Railway → **New Project → Deploy from GitHub repo** → выбери репозиторий.
3. Сервис → **Variables** → добавь:
   - `BOT_TOKEN` — токен от @BotFather
   - `ADMIN_IDS` — твой Telegram ID (несколько — через запятую)
   - `DB_PATH` = `/data/bot.db`
4. **Volume** (чтобы база не пропадала при перезапуске): сервис → **Settings → Volumes → New Volume** → Mount path `/data`.
5. Дождись Deploy. В логах появится «Бот @... запущен».
   Тип сервиса — worker (веб-порт не нужен), запуск берётся из `Procfile`.

⚠️ Без Volume SQLite хранится внутри контейнера и стирается при каждом деплое.

## Как играть
`/start` → ник → главное меню (/menu). Команды: /profile, /business, /crime, /city, /hospital, /top, /bonus, /admin, /id.

- 🏢 Бизнесы платят автоматически каждый час (крон) + кнопка «Собрать доход».
- 🔫 Провал преступления = штраф + потеря HP + тюрьма (можно откупиться).
- 🏥 HP: +1 каждые 2 минуты бесплатно или лечение за деньги. При 0 HP — больница и счёт 5%.
- 🗺 Районы: выше награды — ниже шанс; Промзона с 2 ур., Элитный с 4 ур.
- 💀 Мокруха (с 2 ур.): при провале теряешь ВСЕ деньги и случайный бизнес.
