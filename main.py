from __future__ import annotations
"""Головна точка входу універсального бота.

Цей файл робить лише 4 речі:
1. Завантажує налаштування з .env.
2. Створює підключення до БД.
3. Підключає всі роутери модулів.
4. Запускає polling і фоновий scheduler автопостингу.

Що редагувати тут:
- якщо треба підключити новий модуль, додавай новий router у include_router(...)
- якщо треба змінити глобальні настройки бота, дивись створення Bot(...)
- якщо треба змінити частоту перевірки автопостингу, дивись settings.scheduler_interval_seconds
"""


"""
Telegram API вимагає від тебе аутентифікації за допомогою пари ключів: API ID і API Hash. Ось як їх отримати:

Зайди на сайт https://my.telegram.org.
Авторизуйся за допомогою свого Telegram-акаунта.
Перейдіть у розділ API Development Tools.
Створи застосунок, вказавши довільну назву та платформу (можна вибрати Desktop).
У результаті ти отримаєш API ID і API Hash.
"""

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from app.config import load_settings
from app.db import Database
from app.handlers import ai_media, autopost, common, saas, transfer
from app.services.autopost_service import scheduler_loop


async def main() -> None:
    """Ініціалізує бота, БД, роутери та запускає polling."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s | %(levelname)s | %(name)s | %(message)s',
    )
    settings = load_settings()
    if not settings.bot_token:
        raise RuntimeError('BOT_TOKEN is missing. Fill .env before запуску.')

    # Єдина БД проєкту.
    db = Database(settings.database_path)

    # ParseMode=HTML використовується в багатьох хендлерах.
    # Через це текст з <...> треба або екранувати, або загортати в <code>...</code>.
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # Зберігаємо глобальні об'єкти в dispatcher context.
    # Потім aiogram сам підставляє їх у handler-и як аргументи.
    dp['settings'] = settings
    dp['db'] = db

    # Порядок підключення роутерів:
    # common -> autopost -> ai -> transfer -> saas
    dp.include_router(common.router)
    dp.include_router(autopost.router)
    dp.include_router(ai_media.router)
    dp.include_router(transfer.router)
    dp.include_router(saas.router)

    # Фоновий цикл автопостингу.
    asyncio.create_task(scheduler_loop(bot, db, settings.scheduler_interval_seconds))
    await dp.start_polling(bot)


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        sys.exit(0)
