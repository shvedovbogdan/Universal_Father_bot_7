from __future__ import annotations

"""Базова навігація та загальні команди бота.
"""

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.config import Settings
from app.db import Database
from app.keyboards import ai_menu, autopost_menu, main_menu, saas_menu, transfer_menu

router = Router()


@router.message(CommandStart())
async def start_command(message: Message, settings: Settings, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    role = 'admin' if user.id == settings.admin_id else db.get_role(user.id)
    db.upsert_user(user.id, user.full_name, role=role)
    if user.id == settings.admin_id:
        db.set_role(user.id, 'admin')
    await message.answer(
        """👋 <b>Universal Father Bot — stage 7 all modules</b>

Це вже більш зібрана версія:
• кольорове меню в стилі твоїх старих ботів
• кнопки повернення в головне меню
• профілі автопостингу з ручною відправкою
• імпорт старих медіа-ботів із папки
• AI із живою обробкою
• transfer із Telethon worker
• SaaS-клієнти з активацією і продовженням

Обери потрібний модуль нижче.""",
        reply_markup=main_menu,
    )


@router.message(Command('help'))
@router.message(F.text == '❓ Допомога')
async def help_command(message: Message) -> None:
    await message.answer(
        """🧭 <b>Навігація</b>

🌈 ГОЛОВНЕ МЕНЮ / 🏠 Головне меню — корінь бота
🔙 Назад — повернення з підменю
❌ Скасувати — вийти зі сценарію введення

<b>Розділи</b>
📤 Автопостинг — профілі каналів, папки, ручна відправка, імпорт старих ботів
🎨 AI медіа — генерація і прив’язка результату до профілю
🔁 Перенос контенту — задачі, запуск, зупинка, прогрес
📦 SaaS — клієнти, плани, активація, продовження
📊 Статус системи — коротке зведення

<b>Швидкі команди</b>
/profiles
/new_profile
/import_legacy_profiles
/toggle_profile <id>
/send_profile <id>
/delete_profile <id>
/gen_image <prompt>
/gen_video <prompt>
/new_transfer
/run_transfer <id>
/stop_transfer <id>
/transfer_info <id>
/new_client
/saas_status
/saas_info <id>
/saas_toggle <id>
/saas_extend <id> <days>
/ai_to_profile <job_id> <profile_id>""",
        reply_markup=main_menu,
    )


@router.message(Command('status'))
@router.message(F.text == '📊 Статус системи')
async def status_command(message: Message, settings: Settings, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    profiles = db.list_autopost_profiles(user.id)
    transfer_tasks = db.list_transfer_tasks(user.id)
    clients = db.list_saas_clients(user.id)
    ai_jobs = db.list_ai_jobs(user.id)
    enabled_profiles = sum(1 for item in profiles if item.enabled)
    await message.answer(
        f"""📊 <b>Стан системи</b>

📤 Профілі автопостингу: {len(profiles)} (активних: {enabled_profiles})
🎨 AI задачі: {len(ai_jobs)}
🔁 Transfer tasks: {len(transfer_tasks)}
📦 SaaS clients: {len(clients)}
🗄 База: <code>{settings.database_path}</code>""",
        reply_markup=main_menu,
    )


@router.message(F.text.in_({'🌈 ГОЛОВНЕ МЕНЮ', '🏠 Головне меню'}))
async def back_to_main(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer('Ти знову в головному меню. 🌈', reply_markup=main_menu)


@router.message(F.text.in_({'🔙 Назад', '⬅️ Назад', '❌ Скасувати'}))
async def back_or_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer('Дію скасовано. Повертаю в головне меню.', reply_markup=main_menu)


@router.message(F.text == '📤 Автопостинг')
async def open_autopost_menu(message: Message) -> None:
    await message.answer(
        """📤 <b>Автопостинг</b>

Тут живуть профілі каналів. Один профіль = один канал + свої папки + свій інтервал.
Можна також імпортувати старі бот-папки через кнопку 🧲.""",
        reply_markup=autopost_menu,
    )


@router.message(F.text == '🎨 AI медіа')
async def open_ai_menu(message: Message) -> None:
    await message.answer(
        """🎨 <b>AI медіа</b>

Створи чергу на генерацію зображення або відео.""",
        reply_markup=ai_menu,
    )


@router.message(F.text == '🔁 Перенос контенту')
async def open_transfer_menu(message: Message) -> None:
    await message.answer(
        """🔁 <b>Перенос контенту</b>

Створи задачу переносу між джерелом і цільовим каналом. Після створення її можна реально запустити через Telethon.""",
        reply_markup=transfer_menu,
    )


@router.message(F.text == '📦 SaaS')
async def open_saas_menu(message: Message) -> None:
    await message.answer(
        """📦 <b>SaaS</b>

Тут зберігаються клієнти, токени, нотатки, статуси і дати завершення планів.""",
        reply_markup=saas_menu,
    )
