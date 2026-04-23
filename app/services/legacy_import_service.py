from __future__ import annotations

"""Імпорт старих медіа-ботів у нові профілі автопостингу.
"""

import json
from pathlib import Path

from app.db import Database


def _read_env(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    for raw in path.read_text(encoding='utf-8', errors='ignore').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def _norm_mode(value: str | None) -> str:
    value = (value or '').strip().lower()
    return value if value in {'alternate_photo_video', 'photo_only', 'video_only', 'mixed_random'} else 'alternate_photo_video'


def import_legacy_profiles(db: Database, owner_user_id: int, root_path: str) -> tuple[int, list[str]]:
    root = Path(root_path)
    messages: list[str] = []
    if not root.exists() or not root.is_dir():
        return 0, [f'Папка не знайдена: {root}']

    existing = {(p.name.strip().lower(), p.channel_id.strip()): p.id for p in db.list_autopost_profiles(owner_user_id)}
    imported = 0

    for folder in sorted([p for p in root.iterdir() if p.is_dir()]):
        env_file = folder / '.env'
        cfg_json = folder / 'config.json'
        data: dict[str, str] = {}
        if env_file.exists():
            data.update(_read_env(env_file))
        if cfg_json.exists():
            try:
                raw = json.loads(cfg_json.read_text(encoding='utf-8', errors='ignore'))
                for key, value in raw.items():
                    if isinstance(value, (str, int, float, bool)):
                        data.setdefault(str(key), str(value))
            except Exception as exc:
                messages.append(f'⚠️ {folder.name}: config.json не прочитано ({exc})')

        channel_id = data.get('CHANNEL_ID') or data.get('channel_id') or ''
        if not channel_id:
            messages.append(f'⚠️ {folder.name}: пропущено, бо нема CHANNEL_ID')
            continue

        photo_folder = data.get('PHOTO_FOLDER_PATH') or data.get('PHOTO_FOLDER') or str(folder / 'photos')
        video_folder = data.get('VIDEO_FOLDER_PATH') or data.get('VIDEO_FOLDER') or str(folder / 'videos')
        interval = data.get('INTERVAL_MINUTES') or data.get('interval') or '60'
        caption = data.get('CAPTION') or data.get('DESCRIPTION_TEXT') or data.get('description_text') or ''
        mode = _norm_mode(data.get('PUBLISH_MODE') or data.get('publish_mode'))
        enabled = str(data.get('ENABLED', '0')).lower() in {'1', 'true', 'yes', 'on'}
        key = (folder.name.strip().lower(), channel_id.strip())
        if key in existing:
            messages.append(f'ℹ️ {folder.name}: вже існує як профіль #{existing[key]}')
            continue
        profile_id = db.create_autopost_profile(
            owner_user_id=owner_user_id,
            name=folder.name,
            channel_id=channel_id,
            photo_folder=photo_folder,
            video_folder=video_folder,
            publish_mode=mode,
            interval_minutes=max(1, int(str(interval).strip() or '60')),
            caption=caption,
            enabled=enabled,
        )
        imported += 1
        messages.append(f'✅ {folder.name}: імпортовано як профіль #{profile_id}')
    if imported == 0 and not messages:
        messages.append('У вказаній папці не знайдено підходящих legacy-ботів.')
    return imported, messages
