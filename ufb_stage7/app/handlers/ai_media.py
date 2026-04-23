from __future__ import annotations
"""Хендлери AI-модуля.

Що робить цей файл:
- показує статус ключів AI-провайдерів
- створює задачі на генерацію image/video
- дає команди /gen_image і /gen_video
- одразу запускає фонову обробку задачі, якщо є доступний провайдер
- дозволяє скопіювати результат AI в папку профілю автопостингу
"""

import asyncio
import shutil
from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.config import Settings
from app.db import Database
from app.keyboards import ai_menu, cancel_only_menu
from app.services.ai_service import (
    preferred_provider,
    process_job_and_deliver,
    provider_status,
    provider_summary,
    queue_job,
)
from app.states import NewAiJob

router = Router()


def _job_short_row(job) -> str:
    provider = job['provider'] or '—'
    result_path = job['result_path'] or '—'
    if result_path != '—':
        result_path = Path(str(result_path)).name
    return f"#{job['id']} | {job['job_type']} | {job['status']} | {provider} | {str(job['prompt'])[:36]} | {result_path}"


async def _enqueue_and_maybe_start(
    message: Message,
    state: FSMContext | None,
    db: Database,
    settings: Settings,
    *,
    job_type: str,
    prompt: str,
) -> None:
    user = message.from_user
    if user is None:
        return
    provider = preferred_provider(settings, job_type)
    job_id = queue_job(db, user.id, job_type, prompt, provider=provider)
    if state is not None:
        await state.clear()

    if provider is None:
        await message.answer(
            f'{"🖼" if job_type == "image" else "🎬"} Заявка #{job_id} поставлена в чергу.\n\n'
            f'Зараз нема провайдера для реального виконання.\n\n'
            f'Статус провайдерів:\n{provider_summary(settings)}',
            reply_markup=ai_menu,
        )
        return

    asyncio.create_task(
        process_job_and_deliver(
            message.bot,
            db,
            settings,
            chat_id=message.chat.id,
            user_id=user.id,
            job_id=job_id,
        )
    )

    action_text = 'зображення' if job_type == 'image' else 'відео'
    await message.answer(
        f'⏳ Заявка #{job_id} на генерацію {action_text} прийнята.\n\n'
        f'Провайдер: {provider}\n'
        f'Результат прийде сюди окремим повідомленням.',
        reply_markup=ai_menu,
    )


@router.message(Command('ai_status'))
@router.message(F.text == '🧪 Статус AI провайдерів')
async def ai_status(message: Message, settings: Settings, db: Database) -> None:
    status = provider_status(settings)
    jobs = db.list_ai_jobs(message.from_user.id) if message.from_user else []
    lines = ['🎨 <b>AI-модуль</b>']
    for provider, ok in status.items():
        lines.append(f'• {provider}: {"configured" if ok else "missing key"}')
    lines.append('')
    lines.append(f'У черзі/історії: {len(jobs)} задач')
    lines.append('Команди: <code>/gen_image PROMPT</code> | <code>/gen_video PROMPT</code>')
    lines.append('Прив’язка: <code>/ai_to_profile JOB_ID PROFILE_ID</code>')
    await message.answer('\n'.join(lines), reply_markup=ai_menu)


@router.message(F.text == '🖼️ Створити зображення')
async def ask_image_prompt(message: Message, state: FSMContext) -> None:
    await state.set_state(NewAiJob.image_prompt)
    await message.answer('Надішли prompt для генерації зображення:', reply_markup=cancel_only_menu)


@router.message(NewAiJob.image_prompt)
async def create_image_job(message: Message, state: FSMContext, db: Database, settings: Settings) -> None:
    prompt = (message.text or '').strip()
    await _enqueue_and_maybe_start(message, state, db, settings, job_type='image', prompt=prompt)


@router.message(F.text == '🎬 Створити відео')
async def ask_video_prompt(message: Message, state: FSMContext) -> None:
    await state.set_state(NewAiJob.video_prompt)
    await message.answer('Надішли prompt для генерації відео:', reply_markup=cancel_only_menu)


@router.message(NewAiJob.video_prompt)
async def create_video_job(message: Message, state: FSMContext, db: Database, settings: Settings) -> None:
    prompt = (message.text or '').strip()
    await _enqueue_and_maybe_start(message, state, db, settings, job_type='video', prompt=prompt)


@router.message(F.text == '🗂️ Мої AI задачі')
async def list_ai_jobs(message: Message, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    jobs = db.list_ai_jobs(user.id)
    if not jobs:
        await message.answer('AI задач ще немає.', reply_markup=ai_menu)
        return
    lines = ['🗂 <b>Останні AI задачі</b>']
    for job in jobs:
        lines.append(_job_short_row(job))
    await message.answer('\n'.join(lines), reply_markup=ai_menu)


@router.message(Command('gen_image'))
async def gen_image(message: Message, db: Database, settings: Settings) -> None:
    parts = (message.text or '').split(maxsplit=1)
    if message.from_user is None or len(parts) != 2:
        await message.answer('Використання: <code>/gen_image PROMPT</code>')
        return
    await _enqueue_and_maybe_start(message, None, db, settings, job_type='image', prompt=parts[1].strip())


@router.message(Command('gen_video'))
async def gen_video(message: Message, db: Database, settings: Settings) -> None:
    parts = (message.text or '').split(maxsplit=1)
    if message.from_user is None or len(parts) != 2:
        await message.answer('Використання: <code>/gen_video PROMPT</code>')
        return
    await _enqueue_and_maybe_start(message, None, db, settings, job_type='video', prompt=parts[1].strip())


@router.message(Command('ai_to_profile'))
async def ai_to_profile_command(message: Message, db: Database) -> None:
    parts = (message.text or '').split()
    if message.from_user is None or len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
        await message.answer('Використання: <code>/ai_to_profile JOB_ID PROFILE_ID</code>')
        return
    await _attach_ai_result_to_profile(message, db, int(parts[1]), int(parts[2]))


@router.message(F.text == '📥 AI → профіль')
async def ask_attach_ai_to_profile(message: Message, state: FSMContext) -> None:
    await state.set_state(NewAiJob.attach_to_profile)
    await message.answer('Введи два числа через пробіл: JOB_ID PROFILE_ID\nНаприклад: <code>5 2</code>', reply_markup=cancel_only_menu)


@router.message(NewAiJob.attach_to_profile)
async def handle_attach_ai_to_profile(message: Message, state: FSMContext, db: Database) -> None:
    parts = (message.text or '').split()
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        await message.answer('Потрібно два числові значення: JOB_ID PROFILE_ID')
        return
    await state.clear()
    await _attach_ai_result_to_profile(message, db, int(parts[0]), int(parts[1]))


async def _attach_ai_result_to_profile(message: Message, db: Database, job_id: int, profile_id: int) -> None:
    user = message.from_user
    if user is None:
        return
    job = db.get_ai_job(job_id, user.id)
    if job is None:
        await message.answer('AI задача не знайдена або не твоя.', reply_markup=ai_menu)
        return
    if str(job['status']) != 'done' or not job['result_path']:
        await message.answer('У цієї AI задачі ще немає готового файлу.', reply_markup=ai_menu)
        return
    profile = db.get_autopost_profile(profile_id, user.id)
    if profile is None:
        await message.answer('Профіль автопостингу не знайдений або не твій.', reply_markup=ai_menu)
        return

    source = Path(str(job['result_path']))
    if not source.exists():
        await message.answer('Файл результату не знайдений на диску.', reply_markup=ai_menu)
        return

    is_video = source.suffix.lower() in {'.mp4', '.mov', '.avi', '.mkv'}
    target_dir = Path(profile.video_folder if is_video else profile.photo_folder)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / source.name
    shutil.copy2(source, target)
    await message.answer(
        f'✅ Файл з AI задачі #{job_id} скопійовано в профіль #{profile_id}.\n<code>{target}</code>',
        reply_markup=ai_menu,
    )
