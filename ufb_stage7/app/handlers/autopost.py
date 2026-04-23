from __future__ import annotations

"""Хендлери модуля автопостингу: профілі, імпорт, ручна відправка.
"""

from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.db import AutopostProfile, Database
from app.keyboards import autopost_menu, cancel_only_menu, mode_menu
from app.services.autopost_service import send_profile_post
from app.services.legacy_import_service import import_legacy_profiles
from app.states import ImportLegacyProfiles, ManageAutopostProfile, NewAutopostProfile

router = Router()
VALID_MODES = {'alternate_photo_video', 'photo_only', 'video_only', 'mixed_random'}
PHOTO_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
VIDEO_EXTENSIONS = {'.mp4', '.mov', '.mkv', '.avi'}


def _count_media(folder: str, exts: set[str]) -> int:
    root = Path(folder)
    if not root.exists() or not root.is_dir():
        return 0
    return sum(1 for p in root.rglob('*') if p.is_file() and p.suffix.lower() in exts)


def _profile_card(profile: AutopostProfile) -> str:
    photos = _count_media(profile.photo_folder, PHOTO_EXTENSIONS)
    videos = _count_media(profile.video_folder, VIDEO_EXTENSIONS)
    return (
        f'🧩 <b>Профіль #{profile.id}</b>\n'
        f'Назва: <b>{profile.name}</b>\n'
        f'Канал: <code>{profile.channel_id}</code>\n'
        f'Режим: <code>{profile.publish_mode}</code>\n'
        f'Інтервал: {profile.interval_minutes} хв\n'
        f'Статус: <b>{"ON" if profile.enabled else "OFF"}</b>\n'
        f'Останній тип: {profile.last_post_type}\n'
        f'Останній файл: {profile.last_sent_filename or "—"}\n'
        f'Остання відправка: {profile.last_sent_at or "ще не було"}\n'
        f'Фото: <code>{profile.photo_folder}</code> ({photos})\n'
        f'Відео: <code>{profile.video_folder}</code> ({videos})\n'
        f'Caption: {profile.caption or "—"}'
    )


def _short_profile_list(profiles: list[AutopostProfile]) -> str:
    lines = ['📋 <b>Профілі автопостингу</b>']
    for profile in profiles:
        lines.append(
            f'#{profile.id} | <b>{profile.name}</b> | {profile.channel_id} | '
            f'{profile.interval_minutes} хв | {"ON" if profile.enabled else "OFF"}'
        )
    return '\n'.join(lines)


@router.message(Command('profiles'))
@router.message(F.text == '🟦📋 Список профілів')
async def list_profiles(message: Message, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    profiles = db.list_autopost_profiles(user.id)
    if not profiles:
        await message.answer('Профілів ще немає. Створи перший через кнопку «🟢➕ Створити профіль».', reply_markup=autopost_menu)
        return
    await message.answer(_short_profile_list(profiles), reply_markup=autopost_menu)


@router.message(Command('new_profile'))
@router.message(F.text == '🟢➕ Створити профіль')
async def new_profile(message: Message, state: FSMContext) -> None:
    await state.set_state(NewAutopostProfile.name)
    await message.answer('Введи назву профілю автопостингу:', reply_markup=cancel_only_menu)


@router.message(NewAutopostProfile.name)
async def profile_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=(message.text or '').strip())
    await state.set_state(NewAutopostProfile.channel_id)
    await message.answer('Введи channel_id або @username каналу:', reply_markup=cancel_only_menu)


@router.message(NewAutopostProfile.channel_id)
async def profile_channel(message: Message, state: FSMContext) -> None:
    await state.update_data(channel_id=(message.text or '').strip())
    await state.set_state(NewAutopostProfile.photo_folder)
    await message.answer('Введи шлях до папки з фото:', reply_markup=cancel_only_menu)


@router.message(NewAutopostProfile.photo_folder)
async def profile_photo_folder(message: Message, state: FSMContext) -> None:
    photo_folder = (message.text or '').strip()
    await state.update_data(photo_folder=photo_folder)
    await state.set_state(NewAutopostProfile.video_folder)
    await message.answer(
        f'Фото-папка збережена. Існує зараз: {"так" if Path(photo_folder).exists() else "ні"}\n\n'
        'Тепер введи шлях до папки з відео:'
    )


@router.message(NewAutopostProfile.video_folder)
async def profile_video_folder(message: Message, state: FSMContext) -> None:
    video_folder = (message.text or '').strip()
    await state.update_data(video_folder=video_folder)
    await state.set_state(NewAutopostProfile.interval_minutes)
    await message.answer(
        f'Відео-папка збережена. Існує зараз: {"так" if Path(video_folder).exists() else "ні"}\n\n'
        'Введи інтервал у хвилинах, наприклад 60:'
    )


@router.message(NewAutopostProfile.interval_minutes)
async def profile_interval(message: Message, state: FSMContext) -> None:
    try:
        interval_minutes = int((message.text or '').strip())
        if interval_minutes <= 0:
            raise ValueError
    except ValueError:
        await message.answer('Потрібне додатне число хвилин.')
        return
    await state.update_data(interval_minutes=interval_minutes)
    await state.set_state(NewAutopostProfile.publish_mode)
    await message.answer(
        'Вибери режим публікації:\n'
        '• alternate_photo_video\n'
        '• photo_only\n'
        '• video_only\n'
        '• mixed_random',
        reply_markup=mode_menu,
    )


@router.message(NewAutopostProfile.publish_mode)
async def profile_mode(message: Message, state: FSMContext) -> None:
    mode = (message.text or '').strip()
    if mode not in VALID_MODES:
        await message.answer('Невірний режим. Вибери один із кнопок.', reply_markup=mode_menu)
        return
    await state.update_data(publish_mode=mode)
    await state.set_state(NewAutopostProfile.caption)
    await message.answer('Введи caption для постів або надішли - якщо без підпису:', reply_markup=cancel_only_menu)


@router.message(NewAutopostProfile.caption)
async def profile_caption(message: Message, state: FSMContext, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    data = await state.get_data()
    caption = '' if (message.text or '').strip() == '-' else (message.text or '').strip()
    profile_id = db.create_autopost_profile(
        owner_user_id=user.id,
        name=data['name'],
        channel_id=data['channel_id'],
        photo_folder=data['photo_folder'],
        video_folder=data['video_folder'],
        publish_mode=data['publish_mode'],
        interval_minutes=int(data['interval_minutes']),
        caption=caption,
    )
    profile = db.get_autopost_profile(profile_id, user.id)
    await state.clear()
    await message.answer('✅ Профіль створено успішно.')
    if profile:
        await message.answer(_profile_card(profile), reply_markup=autopost_menu)


@router.message(Command('import_legacy_profiles'))
@router.message(F.text == '🧲📥 Імпорт старих ботів')
async def ask_import_legacy(message: Message, state: FSMContext) -> None:
    await state.set_state(ImportLegacyProfiles.root_path)
    await message.answer(
        'Введи шлях до папки, де лежать старі боти.\n'
        'Наприклад: <code>D:\\Telegram Боти</code> або <code>H:\\Боты_V3</code>',
        reply_markup=cancel_only_menu,
    )


@router.message(ImportLegacyProfiles.root_path)
async def do_import_legacy(message: Message, state: FSMContext, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    root_path = (message.text or '').strip()
    imported, messages = import_legacy_profiles(db, user.id, root_path)
    await state.clear()
    chunks: list[str] = [f'🧲 Імпорт завершено. Додано профілів: <b>{imported}</b>']
    chunks.extend(messages[:20])
    await message.answer('\n'.join(chunks), reply_markup=autopost_menu)


@router.message(Command('toggle_profile'))
async def toggle_profile_command(message: Message, db: Database) -> None:
    await _toggle_from_command(message, db)


async def _toggle_from_command(message: Message, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    parts = (message.text or '').split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer('Використання: /toggle_profile <id>')
        return
    profile_id = int(parts[1])
    new_state = db.toggle_autopost_profile(profile_id, user.id)
    if new_state is None:
        await message.answer('Профіль не знайдено або він не твій.')
        return
    await message.answer(f'Профіль #{profile_id} тепер {"ON" if new_state else "OFF"}.')


@router.message(F.text == '🟡▶️ Увімк/вимк профіль')
async def ask_toggle_profile(message: Message, state: FSMContext) -> None:
    await state.set_state(ManageAutopostProfile.toggle_id)
    await message.answer('Введи ID профілю, який треба увімкнути або вимкнути:', reply_markup=cancel_only_menu)


@router.message(ManageAutopostProfile.toggle_id)
async def handle_toggle_profile(message: Message, state: FSMContext, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    text = (message.text or '').strip()
    if not text.isdigit():
        await message.answer('Потрібен числовий ID профілю.')
        return
    new_state = db.toggle_autopost_profile(int(text), user.id)
    await state.clear()
    if new_state is None:
        await message.answer('Профіль не знайдено або він не твій.', reply_markup=autopost_menu)
        return
    await message.answer(f'Профіль #{text} тепер {"ON" if new_state else "OFF"}.', reply_markup=autopost_menu)


@router.message(Command('send_profile'))
async def send_profile_command(message: Message, db: Database) -> None:
    await _send_from_command(message, db)


async def _send_from_command(message: Message, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    parts = (message.text or '').split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer('Використання: /send_profile <id>')
        return
    profile = db.get_autopost_profile(int(parts[1]), user.id)
    if profile is None:
        await message.answer('Профіль не знайдено або він не твій.')
        return
    ok, result = await send_profile_post(message.bot, db, profile)
    await message.answer(('✅ ' if ok else '⚠️ ') + result)


@router.message(F.text == '🟣🚀 Надіслати профіль зараз')
async def ask_send_profile(message: Message, state: FSMContext) -> None:
    await state.set_state(ManageAutopostProfile.send_id)
    await message.answer('Введи ID профілю для ручної відправки:', reply_markup=cancel_only_menu)


@router.message(ManageAutopostProfile.send_id)
async def handle_send_profile(message: Message, state: FSMContext, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    text = (message.text or '').strip()
    if not text.isdigit():
        await message.answer('Потрібен числовий ID профілю.')
        return
    profile = db.get_autopost_profile(int(text), user.id)
    await state.clear()
    if profile is None:
        await message.answer('Профіль не знайдено або він не твій.', reply_markup=autopost_menu)
        return
    ok, result = await send_profile_post(message.bot, db, profile)
    await message.answer(('✅ ' if ok else '⚠️ ') + result, reply_markup=autopost_menu)


@router.message(F.text == '🔵🧾 Інфо профілю')
async def ask_info_profile(message: Message, state: FSMContext) -> None:
    await state.set_state(ManageAutopostProfile.info_id)
    await message.answer('Введи ID профілю, який треба показати детально:', reply_markup=cancel_only_menu)


@router.message(ManageAutopostProfile.info_id)
async def handle_info_profile(message: Message, state: FSMContext, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    text = (message.text or '').strip()
    if not text.isdigit():
        await message.answer('Потрібен числовий ID профілю.')
        return
    profile = db.get_autopost_profile(int(text), user.id)
    await state.clear()
    if profile is None:
        await message.answer('Профіль не знайдено або він не твій.', reply_markup=autopost_menu)
        return
    await message.answer(_profile_card(profile), reply_markup=autopost_menu)


@router.message(Command('delete_profile'))
async def delete_profile_command(message: Message, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    parts = (message.text or '').split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer('Використання: /delete_profile <id>')
        return
    deleted = db.delete_autopost_profile(int(parts[1]), user.id)
    await message.answer('🗑 Профіль видалено.' if deleted else 'Профіль не знайдено або він не твій.')


@router.message(F.text == '🔴🗑 Видалити профіль')
async def ask_delete_profile(message: Message, state: FSMContext) -> None:
    await state.set_state(ManageAutopostProfile.delete_id)
    await message.answer('Введи ID профілю для видалення:', reply_markup=cancel_only_menu)


@router.message(ManageAutopostProfile.delete_id)
async def handle_delete_profile(message: Message, state: FSMContext, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    text = (message.text or '').strip()
    if not text.isdigit():
        await message.answer('Потрібен числовий ID профілю.')
        return
    deleted = db.delete_autopost_profile(int(text), user.id)
    await state.clear()
    await message.answer('🗑 Профіль видалено.' if deleted else 'Профіль не знайдено або він не твій.', reply_markup=autopost_menu)
