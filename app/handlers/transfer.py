from __future__ import annotations

"""Хендлери transfer-модуля.

Тут уже не просто створення задачі, а й:
- запуск transfer-задачі у фоні
- зупинка активної задачі
- перегляд детальної інформації
- статус готовності Telethon session
"""

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.config import Settings
from app.db import Database
from app.keyboards import cancel_only_menu, transfer_menu
from app.services.transfer_service import (
    session_is_authorized,
    start_transfer_background,
    stop_transfer_background,
    transfer_ready,
)
from app.states import NewTransferTask

router = Router()


def _task_row(task) -> str:
    return (
        f"#{task['id']} | {task['source_chat']} -> {task['target_chat']} | "
        f"limit={task['message_limit']} | status={task['status']} | copied={task['copied_count']}"
    )


@router.message(Command('transfer_status'))
@router.message(F.text == '🧪 Статус transfer модуля')
async def transfer_status(message: Message, settings: Settings, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    tasks = db.list_transfer_tasks(user.id)
    ready = transfer_ready(settings)
    auth = await session_is_authorized(settings) if ready else False
    lines = ['🔁 <b>Transfer-модуль</b>']
    lines.append(f"Telethon config: {'ready' if ready else 'missing API_ID/API_HASH'}")
    lines.append(f"Session auth: {'authorized' if auth else 'not authorized'}")
    lines.append('')
    if not tasks:
        lines.append('Задач ще немає. Створи нову через кнопку «🟢➕ Нова задача переносу».')
    else:
        for task in tasks:
            lines.append(_task_row(task))
    await message.answer('\n'.join(lines), reply_markup=transfer_menu)


@router.message(F.text == '🟦📋 Мої transfer задачі')
async def transfer_tasks_list(message: Message, settings: Settings, db: Database) -> None:
    await transfer_status(message, settings, db)


@router.message(Command('new_transfer'))
@router.message(F.text == '🟢➕ Нова задача переносу')
async def new_transfer(message: Message, state: FSMContext) -> None:
    await state.set_state(NewTransferTask.source_chat)
    await message.answer('Введи source chat/channel:', reply_markup=cancel_only_menu)


@router.message(NewTransferTask.source_chat)
async def transfer_source(message: Message, state: FSMContext) -> None:
    await state.update_data(source_chat=(message.text or '').strip())
    await state.set_state(NewTransferTask.target_chat)
    await message.answer('Введи target chat/channel:', reply_markup=cancel_only_menu)


@router.message(NewTransferTask.target_chat)
async def transfer_target(message: Message, state: FSMContext) -> None:
    await state.update_data(target_chat=(message.text or '').strip())
    await state.set_state(NewTransferTask.message_limit)
    await message.answer('Скільки повідомлень брати за один запуск? Наприклад 100:', reply_markup=cancel_only_menu)


@router.message(NewTransferTask.message_limit)
async def transfer_limit(message: Message, state: FSMContext, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    try:
        limit = int((message.text or '').strip())
        if limit <= 0:
            raise ValueError
    except ValueError:
        await message.answer('Потрібне додатне число.')
        return
    data = await state.get_data()
    task_id = db.create_transfer_task(
        user_id=user.id,
        source_chat=data['source_chat'],
        target_chat=data['target_chat'],
        message_limit=limit,
    )
    await state.clear()
    await message.answer(
        f'✅ Transfer task #{task_id} створено.\n'
        'Тепер можна запустити її через кнопку «🟣🚀 Запустити transfer» або команду /run_transfer <id>.',
        reply_markup=transfer_menu,
    )


@router.message(Command('run_transfer'))
async def run_transfer_command(message: Message, settings: Settings, db: Database) -> None:
    parts = (message.text or '').split(maxsplit=1)
    if message.from_user is None or len(parts) != 2 or not parts[1].isdigit():
        await message.answer('Використання: <code>/run_transfer ID</code>')
        return
    ok, result = await start_transfer_background(
        message.bot,
        db,
        settings,
        chat_id=message.chat.id,
        user_id=message.from_user.id,
        task_id=int(parts[1]),
    )
    await message.answer(('✅ ' if ok else '❌ ') + result, reply_markup=transfer_menu)


@router.message(F.text == '🟣🚀 Запустити transfer')
async def ask_run_transfer(message: Message, state: FSMContext) -> None:
    await state.set_state(NewTransferTask.run_id)
    await message.answer('Введи ID transfer-задачі для запуску:', reply_markup=cancel_only_menu)


@router.message(NewTransferTask.run_id)
async def handle_run_transfer(message: Message, state: FSMContext, settings: Settings, db: Database) -> None:
    if message.from_user is None or not (message.text or '').strip().isdigit():
        await message.answer('Потрібен числовий ID.')
        return
    task_id = int((message.text or '').strip())
    await state.clear()
    ok, result = await start_transfer_background(
        message.bot,
        db,
        settings,
        chat_id=message.chat.id,
        user_id=message.from_user.id,
        task_id=task_id,
    )
    await message.answer(('✅ ' if ok else '❌ ') + result, reply_markup=transfer_menu)


@router.message(Command('stop_transfer'))
async def stop_transfer_command(message: Message, db: Database) -> None:
    parts = (message.text or '').split(maxsplit=1)
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer('Використання: <code>/stop_transfer ID</code>')
        return
    ok, result = stop_transfer_background(db, int(parts[1]))
    await message.answer(('✅ ' if ok else '❌ ') + result, reply_markup=transfer_menu)


@router.message(F.text == '🟥⏹ Зупинити transfer')
async def ask_stop_transfer(message: Message, state: FSMContext) -> None:
    await state.set_state(NewTransferTask.stop_id)
    await message.answer('Введи ID active transfer-задачі для зупинки:', reply_markup=cancel_only_menu)


@router.message(NewTransferTask.stop_id)
async def handle_stop_transfer(message: Message, state: FSMContext, db: Database) -> None:
    text = (message.text or '').strip()
    if not text.isdigit():
        await message.answer('Потрібен числовий ID.')
        return
    ok, result = stop_transfer_background(db, int(text))
    await state.clear()
    await message.answer(('✅ ' if ok else '❌ ') + result, reply_markup=transfer_menu)


@router.message(Command('transfer_info'))
async def transfer_info_command(message: Message, db: Database) -> None:
    parts = (message.text or '').split(maxsplit=1)
    if message.from_user is None or len(parts) != 2 or not parts[1].isdigit():
        await message.answer('Використання: <code>/transfer_info ID</code>')
        return
    task = db.get_transfer_task(int(parts[1]), message.from_user.id)
    if task is None:
        await message.answer('Transfer-задача не знайдена або не твоя.')
        return
    await message.answer(
        '🔵 <b>Інфо transfer</b>\n\n'
        f"ID: <code>{task['id']}</code>\n"
        f"Source: <code>{task['source_chat']}</code>\n"
        f"Target: <code>{task['target_chat']}</code>\n"
        f"Limit: {task['message_limit']}\n"
        f"Status: {task['status']}\n"
        f"Copied: {task['copied_count']}\n"
        f"Last error: <code>{task['last_error'] or '-'}</code>",
        reply_markup=transfer_menu,
    )


@router.message(F.text == '🔵🧾 Інфо transfer')
async def ask_transfer_info(message: Message, state: FSMContext) -> None:
    await state.set_state(NewTransferTask.info_id)
    await message.answer('Введи ID transfer-задачі:', reply_markup=cancel_only_menu)


@router.message(NewTransferTask.info_id)
async def handle_transfer_info(message: Message, state: FSMContext, db: Database) -> None:
    if message.from_user is None or not (message.text or '').strip().isdigit():
        await message.answer('Потрібен числовий ID.')
        return
    task = db.get_transfer_task(int((message.text or '').strip()), message.from_user.id)
    await state.clear()
    if task is None:
        await message.answer('Transfer-задача не знайдена або не твоя.', reply_markup=transfer_menu)
        return
    await message.answer(
        '🔵 <b>Інфо transfer</b>\n\n'
        f"ID: <code>{task['id']}</code>\n"
        f"Source: <code>{task['source_chat']}</code>\n"
        f"Target: <code>{task['target_chat']}</code>\n"
        f"Limit: {task['message_limit']}\n"
        f"Status: {task['status']}\n"
        f"Copied: {task['copied_count']}\n"
        f"Last error: <code>{task['last_error'] or '-'}</code>",
        reply_markup=transfer_menu,
    )
