from __future__ import annotations

"""Сервісний шар AI-модуля.

Що тут є:
- перевірка ключів провайдерів
- вибір провайдера для задачі
- реальна генерація зображень через Google GenAI
- реальна генерація відео через Google GenAI / Veo
- фонова обробка AI-задач з відправкою результату назад у Telegram

Важливо:
- для картинок намагаємось використати gemini-2.5-flash-image,
  а якщо цей шлях не відпрацював — пробуємо Imagen як fallback;
- для відео використовується Veo preview, тому обробка може бути повільнішою.
"""

import asyncio
import logging
import time
from pathlib import Path
from typing import Any

from aiogram import Bot
from aiogram.types import FSInputFile

from app.config import BASE_DIR, Settings
from app.db import Database
from app.keyboards import ai_menu

logger = logging.getLogger(__name__)


def provider_status(settings: Settings) -> dict[str, bool]:
    return {
        'Anthropic': bool(settings.anthropic_api_key),
        'Google GenAI': bool(settings.google_genai_api_key),
        'ElevenLabs': bool(settings.elevenlabs_api_key),
    }


def provider_summary(settings: Settings) -> str:
    status = provider_status(settings)
    return '\n'.join(f'• {name}: {"готово" if ok else "немає ключа"}' for name, ok in status.items())


def preferred_provider(settings: Settings, job_type: str) -> str | None:
    """Повертає найкращий доступний провайдер для типу задачі."""
    if settings.google_genai_api_key:
        return 'Google GenAI'
    if job_type == 'image' and settings.anthropic_api_key:
        # Anthropic може бути корисним для майбутніх workflow, але не для картинки напряму.
        return 'Anthropic'
    return None


def queue_job(db: Database, user_id: int, job_type: str, prompt: str, provider: str | None = None) -> int:
    return db.create_ai_job(user_id=user_id, job_type=job_type, prompt=prompt, provider=provider)


def _outputs_root() -> Path:
    root = BASE_DIR / 'data' / 'ai_outputs'
    root.mkdir(parents=True, exist_ok=True)
    return root


def _job_output_path(job_id: int, user_id: int, suffix: str) -> Path:
    user_dir = _outputs_root() / f'user_{user_id}'
    user_dir.mkdir(parents=True, exist_ok=True)
    return user_dir / f'job_{job_id}{suffix}'


def _import_google_genai() -> tuple[Any, Any]:
    from google import genai
    from google.genai import types
    return genai, types


def _save_image_from_generate_content(response: Any, output_path: Path) -> bool:
    parts = getattr(response, 'parts', None) or []
    for part in parts:
        inline_data = getattr(part, 'inline_data', None)
        if inline_data is None:
            continue
        if hasattr(part, 'as_image'):
            image = part.as_image()
            image.save(output_path)
            return True
        data = getattr(inline_data, 'data', None)
        if data:
            output_path.write_bytes(data)
            return True
    return False


def _save_image_from_generate_images(response: Any, output_path: Path) -> bool:
    generated = getattr(response, 'generated_images', None) or []
    if not generated:
        return False
    image_obj = getattr(generated[0], 'image', None)
    if image_obj is None:
        return False
    if hasattr(image_obj, 'image_bytes') and image_obj.image_bytes:
        output_path.write_bytes(image_obj.image_bytes)
        return True
    if hasattr(image_obj, 'save'):
        image_obj.save(output_path)
        return True
    return False


def _generate_image_google(prompt: str, settings: Settings, output_path: Path) -> tuple[str, Path]:
    genai, types = _import_google_genai()
    client = genai.Client(api_key=settings.google_genai_api_key)

    # 1) Швидкий і доступний варіант через Gemini image model.
    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash-image',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=['IMAGE'],
            ),
        )
        if _save_image_from_generate_content(response, output_path):
            return 'Google GenAI', output_path
    except Exception as exc:  # pragma: no cover - fallback path
        logger.warning('Gemini image generation failed, will try Imagen fallback: %s', exc)

    # 2) Fallback через Imagen.
    response = client.models.generate_images(
        model='imagen-4.0-generate-001',
        prompt=prompt,
        config=types.GenerateImagesConfig(
            number_of_images=1,
            output_mime_type='image/png',
        ),
    )
    if _save_image_from_generate_images(response, output_path):
        return 'Google GenAI', output_path

    raise RuntimeError('Google GenAI returned no image bytes.')


def _generate_video_google(prompt: str, settings: Settings, output_path: Path) -> tuple[str, Path]:
    genai, types = _import_google_genai()
    client = genai.Client(api_key=settings.google_genai_api_key)

    operation = client.models.generate_videos(
        model='veo-3.1-generate-preview',
        prompt=prompt,
        config=types.GenerateVideosConfig(
            number_of_videos=1,
            duration_seconds=5,
            enhance_prompt=True,
        ),
    )

    while not operation.done:
        time.sleep(20)
        operation = client.operations.get(operation)

    generated_video = operation.response.generated_videos[0]
    if hasattr(client, 'files') and hasattr(client.files, 'download'):
        try:
            client.files.download(file=generated_video.video)
        except Exception:
            # У деяких середовищах download не обов'язковий перед save.
            pass
    generated_video.video.save(output_path)
    return 'Google GenAI', output_path


async def process_job_and_deliver(
    bot: Bot,
    db: Database,
    settings: Settings,
    *,
    chat_id: int,
    user_id: int,
    job_id: int,
) -> None:
    """Бере AI-задачу з БД, виконує її і відправляє результат у чат.

    Ця функція запускається у фоновому asyncio task, щоб не блокувати polling.
    """
    job = db.get_ai_job(job_id, user_id)
    if job is None:
        return

    provider = preferred_provider(settings, str(job['job_type']))
    if provider is None:
        db.mark_ai_job_failed(job_id, 'Немає налаштованого провайдера для цієї задачі.')
        await bot.send_message(chat_id, f'❌ AI задача #{job_id} не виконана: немає налаштованого провайдера.', reply_markup=ai_menu)
        return

    db.mark_ai_job_running(job_id, provider)

    try:
        prompt = str(job['prompt'])
        job_type = str(job['job_type'])

        if job_type == 'image':
            output_path = _job_output_path(job_id, user_id, '.png')
            used_provider, result_path = await asyncio.to_thread(_generate_image_google, prompt, settings, output_path)
            db.mark_ai_job_done(job_id, str(result_path), used_provider)
            await bot.send_photo(
                chat_id,
                FSInputFile(result_path),
                caption=f'✅ Зображення для задачі #{job_id} готове.\nПровайдер: {used_provider}',
                reply_markup=ai_menu,
            )
            return

        if job_type == 'video':
            output_path = _job_output_path(job_id, user_id, '.mp4')
            used_provider, result_path = await asyncio.to_thread(_generate_video_google, prompt, settings, output_path)
            db.mark_ai_job_done(job_id, str(result_path), used_provider)
            await bot.send_video(
                chat_id,
                FSInputFile(result_path),
                caption=f'✅ Відео для задачі #{job_id} готове.\nПровайдер: {used_provider}',
                reply_markup=ai_menu,
            )
            return

        raise RuntimeError(f'Невідомий тип AI задачі: {job_type}')

    except Exception as exc:
        logger.exception('AI job %s failed', job_id)
        db.mark_ai_job_failed(job_id, str(exc), provider)
        await bot.send_message(
            chat_id,
            f'❌ AI задача #{job_id} завершилась з помилкою.\n\n<code>{str(exc)[:1500]}</code>',
            reply_markup=ai_menu,
        )
