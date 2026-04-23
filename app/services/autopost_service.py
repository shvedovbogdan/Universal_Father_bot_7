from __future__ import annotations

"""Сервіс автопостингу: вибір файлів, антиповтор, ручна/автоматична відправка.
"""

import asyncio
import logging
import random
from datetime import datetime, timedelta
from pathlib import Path

from aiogram import Bot

from app.db import AutopostProfile, Database

logger = logging.getLogger(__name__)
PHOTO_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
VIDEO_EXTENSIONS = {'.mp4', '.mov', '.mkv', '.avi'}


def _collect_files(folder: str, extensions: set[str]) -> list[Path]:
    root = Path(folder)
    if not root.exists() or not root.is_dir():
        return []
    return sorted([path for path in root.rglob('*') if path.is_file() and path.suffix.lower() in extensions])


def _should_send(profile: AutopostProfile) -> bool:
    if not profile.enabled:
        return False
    if not profile.last_sent_at:
        return True
    try:
        last_dt = datetime.fromisoformat(profile.last_sent_at)
    except ValueError:
        return True
    return datetime.utcnow() - last_dt >= timedelta(minutes=profile.interval_minutes)


def _pick_target_type(profile: AutopostProfile, photos: list[Path], videos: list[Path]) -> str | None:
    if profile.publish_mode == 'photo_only':
        return 'photo' if photos else None
    if profile.publish_mode == 'video_only':
        return 'video' if videos else None
    if profile.publish_mode == 'mixed_random':
        available: list[str] = []
        if photos:
            available.append('photo')
        if videos:
            available.append('video')
        return random.choice(available) if available else None
    target_type = 'photo' if profile.last_post_type == 'video' else 'video'
    if target_type == 'photo' and not photos:
        return 'video' if videos else None
    if target_type == 'video' and not videos:
        return 'photo' if photos else None
    return target_type


def _pick_file(files: list[Path], last_sent_filename: str | None) -> Path:
    if not files:
        raise ValueError('no files to pick')
    if last_sent_filename:
        filtered = [p for p in files if p.name != last_sent_filename]
        if filtered:
            files = filtered
    return random.choice(files)


async def send_profile_post(bot: Bot, db: Database, profile: AutopostProfile) -> tuple[bool, str]:
    photos = _collect_files(profile.photo_folder, PHOTO_EXTENSIONS)
    videos = _collect_files(profile.video_folder, VIDEO_EXTENSIONS)
    target_type = _pick_target_type(profile, photos, videos)

    if target_type is None:
        return False, (
            f'Профіль #{profile.id}: у папках немає підходящих файлів.\n'
            f'Фото: {profile.photo_folder}\nВідео: {profile.video_folder}'
        )

    source_files = photos if target_type == 'photo' else videos
    file_path = _pick_file(source_files, profile.last_sent_filename)
    caption = profile.caption or None

    try:
        with file_path.open('rb') as file_obj:
            if target_type == 'photo':
                await bot.send_photo(chat_id=profile.channel_id, photo=file_obj, caption=caption)
            else:
                await bot.send_video(chat_id=profile.channel_id, video=file_obj, caption=caption)
        db.touch_profile_sent(profile.id, target_type, file_path.name)
        return True, f'Профіль #{profile.id}: відправлено {target_type} → {profile.channel_id}.\nФайл: {file_path.name}'
    except Exception as exc:  # pragma: no cover
        logger.exception('Failed to send autopost profile %s', profile.id)
        return False, f'Профіль #{profile.id}: помилка відправки — {exc}'


async def scheduler_loop(bot: Bot, db: Database, poll_seconds: int) -> None:
    while True:
        profiles = db.list_autopost_profiles()
        for profile in profiles:
            if _should_send(profile):
                ok, message = await send_profile_post(bot, db, profile)
                logger.info(message)
        await asyncio.sleep(max(5, poll_seconds))
