from __future__ import annotations
"""Завантаження конфігурації з .env.

Редагувати цей файл варто, якщо ти:
- додаєш нову змінну середовища
- хочеш змінити значення за замовчуванням
- хочеш додати типізацію для нового модуля
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / '.env')


def _to_int(name: str, default: int = 0) -> int:
    """Безпечно читає int зі змінної середовища."""
    raw = os.getenv(name, str(default)).strip()
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    bot_token: str
    admin_id: int
    database_path: Path
    scheduler_interval_seconds: int
    default_timezone: str
    anthropic_api_key: str
    google_genai_api_key: str
    elevenlabs_api_key: str
    transfer_api_id: str
    transfer_api_hash: str
    transfer_session_name: str
    transfer_poll_seconds: int


def load_settings() -> Settings:
    """Повертає готовий об'єкт Settings для всього бота."""
    return Settings(
        bot_token=os.getenv('BOT_TOKEN', '').strip(),
        admin_id=_to_int('ADMIN_ID', 0),
        database_path=Path(os.getenv('DATABASE_PATH', str(BASE_DIR / 'data' / 'universal_bot.db'))),
        scheduler_interval_seconds=_to_int('SCHEDULER_INTERVAL_SECONDS', 20),
        default_timezone=os.getenv('DEFAULT_TIMEZONE', 'Europe/Kyiv').strip(),
        anthropic_api_key=os.getenv('ANTHROPIC_API_KEY', '').strip(),
        google_genai_api_key=os.getenv('GOOGLE_GENAI_API_KEY', '').strip(),
        elevenlabs_api_key=os.getenv('ELEVENLABS_API_KEY', '').strip(),
        transfer_api_id=os.getenv('TRANSFER_API_ID', '').strip(),
        transfer_api_hash=os.getenv('TRANSFER_API_HASH', '').strip(),
        transfer_session_name=os.getenv('TRANSFER_SESSION_NAME', 'universal_transfer').strip(),
        transfer_poll_seconds=_to_int('TRANSFER_POLL_SECONDS', 30),
    )
