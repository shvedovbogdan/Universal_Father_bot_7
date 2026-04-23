from __future__ import annotations
"""Разова авторизація Telethon session для transfer-модуля.

Як використовувати:
1. Запусти цей файл окремо: python authorize_transfer.py
2. Введи номер телефону Telegram
3. Введи код, який прийде в Telegram
4. Після успішної авторизації transfer-модуль у боті почне працювати

Цей файл не треба запускати постійно. Він лише створює session-файл.
"""

import asyncio

from app.config import load_settings
from app.services.transfer_service import build_client, transfer_session_path


async def main() -> None:
    settings = load_settings()
    if not settings.transfer_api_id or not settings.transfer_api_hash:
        raise RuntimeError('У .env немає TRANSFER_API_ID / TRANSFER_API_HASH')
    client = build_client(settings)
    await client.start()
    me = await client.get_me()
    print(f'Transfer session authorized for: {me.username or me.id}')
    print(f'Session file: {transfer_session_path(settings)}')
    await client.disconnect()


if __name__ == '__main__':
    asyncio.run(main())
