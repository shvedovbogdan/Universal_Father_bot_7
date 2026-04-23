from __future__ import annotations

"""Transfer-модуль на базі Telethon.

Що тут є:
- перевірка готовності transfer-конфігу в .env
- створення Telethon session client
- реальний перенос повідомлень із source у target
- фонова обробка transfer-задачі з відправкою статусу назад у бот

Важливо:
- для роботи потрібні TRANSFER_API_ID, TRANSFER_API_HASH і вже авторизована session;
- session створюється окремо скриптом authorize_transfer.py;
- якщо session не авторизована, модуль чесно скаже про це в чат.
"""

import asyncio
import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Optional

from aiogram import Bot
from telethon import TelegramClient
from telethon.tl.custom.message import Message as TLMessage

from app.config import BASE_DIR, Settings
from app.db import Database
from app.keyboards import transfer_menu

logger = logging.getLogger(__name__)


_ACTIVE_TRANSFER_TASKS: dict[int, asyncio.Task] = {}


def transfer_ready(settings: Settings) -> bool:
    return bool(settings.transfer_api_id and settings.transfer_api_hash)


def transfer_session_path(settings: Settings) -> Path:
    session_dir = BASE_DIR / 'data' / 'transfer_sessions'
    session_dir.mkdir(parents=True, exist_ok=True)
    return session_dir / settings.transfer_session_name


def build_client(settings: Settings) -> TelegramClient:
    return TelegramClient(
        str(transfer_session_path(settings)),
        int(settings.transfer_api_id),
        settings.transfer_api_hash,
    )


async def session_is_authorized(settings: Settings) -> bool:
    if not transfer_ready(settings):
        return False
    client = build_client(settings)
    await client.connect()
    try:
        return await client.is_user_authorized()
    finally:
        await client.disconnect()


async def _copy_single_message(client: TelegramClient, source_message: TLMessage, target_chat: str, download_dir: Path) -> int:
    """Копіює одне повідомлення.

    Повертає 1, якщо щось реально відправлено, і 0, якщо повідомлення було пустим/службовим.
    """
    text = source_message.message or ''
    if source_message.media:
        file_path = await source_message.download_media(file=download_dir)
        if file_path is None:
            return 0
        await client.send_file(target_chat, file_path, caption=text or None)
        return 1
    if text.strip():
        await client.send_message(target_chat, text)
        return 1
    return 0


async def run_transfer_task(db: Database, settings: Settings, task_id: int, user_id: int) -> tuple[bool, str]:
    task_row = db.get_transfer_task(task_id, user_id)
    if task_row is None:
        return False, 'Transfer-задача не знайдена або не твоя.'
    if not transfer_ready(settings):
        return False, 'У .env немає TRANSFER_API_ID / TRANSFER_API_HASH.'

    client = build_client(settings)
    await client.connect()
    try:
        if not await client.is_user_authorized():
            return False, (
                'Telethon session ще не авторизована.\n\n'
                'Запусти authorize_transfer.py у папці проєкту, введи номер телефону і код, '
                'після цього transfer почне працювати.'
            )

        source_chat = str(task_row['source_chat'])
        target_chat = str(task_row['target_chat'])
        limit = int(task_row['message_limit'])

        copied = 0
        db.update_transfer_task_status(task_id, 'running')
        with TemporaryDirectory(prefix='ufb_transfer_') as tmp_dir:
            download_dir = Path(tmp_dir)
            messages = []
            async for msg in client.iter_messages(source_chat, limit=limit):
                messages.append(msg)
            # Щоб порядок був більш природний, шлемо від старіших до новіших.
            for msg in reversed(messages):
                copied += await _copy_single_message(client, msg, target_chat, download_dir)

        db.update_transfer_task_progress(task_id, copied, 'done')
        return True, f'Transfer #{task_id} завершено. Скопійовано повідомлень: {copied}.'
    except Exception as exc:  # pragma: no cover
        logger.exception('Transfer task %s failed', task_id)
        db.update_transfer_task_status(task_id, 'failed', str(exc))
        return False, f'Transfer #{task_id} завершився з помилкою: {exc}'
    finally:
        await client.disconnect()


async def process_transfer_and_report(
    bot: Bot,
    db: Database,
    settings: Settings,
    *,
    chat_id: int,
    user_id: int,
    task_id: int,
) -> None:
    ok, message = await run_transfer_task(db, settings, task_id, user_id)
    await bot.send_message(chat_id, ('✅ ' if ok else '❌ ') + message, reply_markup=transfer_menu)


async def start_transfer_background(
    bot: Bot,
    db: Database,
    settings: Settings,
    *,
    chat_id: int,
    user_id: int,
    task_id: int,
) -> tuple[bool, str]:
    if task_id in _ACTIVE_TRANSFER_TASKS and not _ACTIVE_TRANSFER_TASKS[task_id].done():
        return False, f'Transfer #{task_id} уже виконується.'
    task = asyncio.create_task(
        process_transfer_and_report(bot, db, settings, chat_id=chat_id, user_id=user_id, task_id=task_id)
    )
    _ACTIVE_TRANSFER_TASKS[task_id] = task
    return True, f'Transfer #{task_id} запущено у фоні.'


def stop_transfer_background(db: Database, task_id: int) -> tuple[bool, str]:
    task = _ACTIVE_TRANSFER_TASKS.get(task_id)
    if task is None or task.done():
        return False, f'Активний transfer #{task_id} зараз не виконується.'
    task.cancel()
    db.update_transfer_task_status(task_id, 'stopped', 'Зупинено вручну')
    return True, f'Transfer #{task_id} зупинено.'
