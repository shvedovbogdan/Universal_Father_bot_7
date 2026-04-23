from __future__ import annotations

"""Хендлери SaaS-модуля.

У варіанті одного універсального бота цей модуль відповідає за CRM/оренду:
- картки клієнтів
- статуси draft/active/suspended/expired
- токен клієнта (опційно, якщо захочеш знову перейти до multi-bot runtime)
- дати продовження та нотатки
"""

from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from app.db import Database
from app.keyboards import cancel_only_menu, saas_menu
from app.states import NewSaasClient

router = Router()


def _client_row(client) -> str:
    exp = client['expires_at'] or '-'
    return f"#{client['id']} | {client['client_name']} | {client['status']} | exp={exp}"


def _client_card(client) -> str:
    token_state = 'є' if client['bot_token'] else 'немає'
    return (
        '📦 <b>SaaS-клієнт</b>\n\n'
        f"ID: <code>{client['id']}</code>\n"
        f"Ім'я: <b>{client['client_name']}</b>\n"
        f"Статус: <b>{client['status']}</b>\n"
        f"План (днів): {client['plan_days']}\n"
        f"Бот-токен: {token_state}\n"
        f"Expires at: <code>{client['expires_at'] or '-'}</code>\n"
        f"Нотатки: <code>{client['notes'] or '-'}</code>"
    )


@router.message(Command('saas_status'))
@router.message(F.text == '🧪 Статус SaaS модуля')
async def saas_status(message: Message, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    clients = db.list_saas_clients(user.id)
    if not clients:
        await message.answer(
            '📦 <b>SaaS-модуль</b>\n\n'
            'Клієнтів ще немає. Створи першого через кнопку «🟢➕ Новий SaaS клієнт».',
            reply_markup=saas_menu,
        )
        return
    lines = ['📦 <b>Мої SaaS клієнти</b>']
    for client in clients:
        lines.append(_client_row(client))
    await message.answer('\n'.join(lines), reply_markup=saas_menu)


@router.message(F.text == '🟦📋 Мої SaaS клієнти')
async def saas_client_list(message: Message, db: Database) -> None:
    await saas_status(message, db)


@router.message(Command('new_client'))
@router.message(F.text == '🟢➕ Новий SaaS клієнт')
async def new_client(message: Message, state: FSMContext) -> None:
    await state.set_state(NewSaasClient.client_name)
    await message.answer('Введи імʼя нового SaaS-клієнта:', reply_markup=cancel_only_menu)


@router.message(NewSaasClient.client_name)
async def save_client_name(message: Message, state: FSMContext) -> None:
    await state.update_data(client_name=(message.text or '').strip())
    await state.set_state(NewSaasClient.bot_token)
    await message.answer('Введи токен клієнтського бота або надішли - якщо поки без токена:', reply_markup=cancel_only_menu)


@router.message(NewSaasClient.bot_token)
async def save_client_token(message: Message, state: FSMContext) -> None:
    token = (message.text or '').strip()
    await state.update_data(bot_token='' if token == '-' else token)
    await state.set_state(NewSaasClient.plan_days)
    await message.answer('Скільки днів плану за замовчуванням? Наприклад 30:', reply_markup=cancel_only_menu)


@router.message(NewSaasClient.plan_days)
async def save_client_days(message: Message, state: FSMContext) -> None:
    try:
        days = int((message.text or '').strip())
        if days <= 0:
            raise ValueError
    except ValueError:
        await message.answer('Потрібне додатне число днів.')
        return
    await state.update_data(plan_days=days)
    await state.set_state(NewSaasClient.notes)
    await message.answer('Введи нотатки для клієнта або надішли - якщо без нотаток:', reply_markup=cancel_only_menu)


@router.message(NewSaasClient.notes)
async def save_client(message: Message, state: FSMContext, db: Database) -> None:
    user = message.from_user
    if user is None:
        return
    data = await state.get_data()
    notes = '' if (message.text or '').strip() == '-' else (message.text or '').strip()
    client_id = db.create_saas_client(
        owner_user_id=user.id,
        client_name=data['client_name'],
        bot_token=data.get('bot_token', ''),
        notes=notes,
        plan_days=int(data['plan_days']),
        status='draft',
    )
    await state.clear()
    await message.answer(
        f'✅ SaaS-клієнт #{client_id} створений.\n'
        'Тепер його можна активувати, подивитися інфо або продовжити.',
        reply_markup=saas_menu,
    )


@router.message(Command('saas_info'))
async def saas_info_command(message: Message, db: Database) -> None:
    parts = (message.text or '').split(maxsplit=1)
    if message.from_user is None or len(parts) != 2 or not parts[1].isdigit():
        await message.answer('Використання: <code>/saas_info ID</code>')
        return
    client = db.get_saas_client(int(parts[1]), message.from_user.id)
    if client is None:
        await message.answer('SaaS-клієнт не знайдений або не твій.')
        return
    await message.answer(_client_card(client), reply_markup=saas_menu)


@router.message(F.text == '🔵🧾 Інфо SaaS клієнта')
async def ask_client_info(message: Message, state: FSMContext) -> None:
    await state.set_state(NewSaasClient.info_id)
    await message.answer('Введи ID SaaS-клієнта:', reply_markup=cancel_only_menu)


@router.message(NewSaasClient.info_id)
async def handle_client_info(message: Message, state: FSMContext, db: Database) -> None:
    if message.from_user is None or not (message.text or '').strip().isdigit():
        await message.answer('Потрібен числовий ID.')
        return
    client = db.get_saas_client(int((message.text or '').strip()), message.from_user.id)
    await state.clear()
    if client is None:
        await message.answer('SaaS-клієнт не знайдений або не твій.', reply_markup=saas_menu)
        return
    await message.answer(_client_card(client), reply_markup=saas_menu)


@router.message(Command('saas_toggle'))
async def saas_toggle_command(message: Message, db: Database) -> None:
    parts = (message.text or '').split(maxsplit=1)
    if message.from_user is None or len(parts) != 2 or not parts[1].isdigit():
        await message.answer('Використання: <code>/saas_toggle ID</code>')
        return
    client = db.get_saas_client(int(parts[1]), message.from_user.id)
    if client is None:
        await message.answer('SaaS-клієнт не знайдений або не твій.')
        return
    new_status = 'active' if str(client['status']) != 'active' else 'suspended'
    expires_at = None
    if new_status == 'active':
        expires_at = (datetime.utcnow() + timedelta(days=int(client['plan_days']))).strftime('%Y-%m-%d %H:%M:%S')
    db.update_saas_client(int(client['id']), message.from_user.id, status=new_status, expires_at=expires_at)
    await message.answer(f'✅ SaaS-клієнт #{client["id"]} тепер у статусі {new_status}.', reply_markup=saas_menu)


@router.message(F.text == '🟡▶️ Активувати/призупинити SaaS')
async def ask_saas_toggle(message: Message, state: FSMContext) -> None:
    await state.set_state(NewSaasClient.toggle_id)
    await message.answer('Введи ID SaaS-клієнта для зміни статусу:', reply_markup=cancel_only_menu)


@router.message(NewSaasClient.toggle_id)
async def handle_saas_toggle(message: Message, state: FSMContext, db: Database) -> None:
    if message.from_user is None or not (message.text or '').strip().isdigit():
        await message.answer('Потрібен числовий ID.')
        return
    client = db.get_saas_client(int((message.text or '').strip()), message.from_user.id)
    await state.clear()
    if client is None:
        await message.answer('SaaS-клієнт не знайдений або не твій.', reply_markup=saas_menu)
        return
    new_status = 'active' if str(client['status']) != 'active' else 'suspended'
    expires_at = None
    if new_status == 'active':
        expires_at = (datetime.utcnow() + timedelta(days=int(client['plan_days']))).strftime('%Y-%m-%d %H:%M:%S')
    db.update_saas_client(int(client['id']), message.from_user.id, status=new_status, expires_at=expires_at)
    await message.answer(f'✅ SaaS-клієнт #{client["id"]} тепер у статусі {new_status}.', reply_markup=saas_menu)


@router.message(Command('saas_extend'))
async def saas_extend_command(message: Message, db: Database) -> None:
    parts = (message.text or '').split()
    if message.from_user is None or len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
        await message.answer('Використання: <code>/saas_extend ID DAYS</code>')
        return
    client_id = int(parts[1])
    days = int(parts[2])
    client = db.get_saas_client(client_id, message.from_user.id)
    if client is None:
        await message.answer('SaaS-клієнт не знайдений або не твій.')
        return
    base = datetime.utcnow()
    if client['expires_at']:
        try:
            base = max(base, datetime.fromisoformat(str(client['expires_at'])))
        except ValueError:
            pass
    expires_at = (base + timedelta(days=days)).strftime('%Y-%m-%d %H:%M:%S')
    db.update_saas_client(client_id, message.from_user.id, expires_at=expires_at, status='active')
    await message.answer(f'✅ SaaS-клієнт #{client_id} продовжено на {days} днів.', reply_markup=saas_menu)


@router.message(F.text == '➕ Продoвжити SaaS')
async def ask_saas_extend(message: Message, state: FSMContext) -> None:
    await state.set_state(NewSaasClient.extend_payload)
    await message.answer('Введи два числа через пробіл: ID DAYS\nНаприклад: 3 30', reply_markup=cancel_only_menu)


@router.message(NewSaasClient.extend_payload)
async def handle_saas_extend(message: Message, state: FSMContext, db: Database) -> None:
    parts = (message.text or '').split()
    if message.from_user is None or len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        await message.answer('Потрібен формат: ID DAYS')
        return
    client_id = int(parts[0])
    days = int(parts[1])
    client = db.get_saas_client(client_id, message.from_user.id)
    await state.clear()
    if client is None:
        await message.answer('SaaS-клієнт не знайдений або не твій.', reply_markup=saas_menu)
        return
    base = datetime.utcnow()
    if client['expires_at']:
        try:
            base = max(base, datetime.fromisoformat(str(client['expires_at'])))
        except ValueError:
            pass
    expires_at = (base + timedelta(days=days)).strftime('%Y-%m-%d %H:%M:%S')
    db.update_saas_client(client_id, message.from_user.id, expires_at=expires_at, status='active')
    await message.answer(f'✅ SaaS-клієнт #{client_id} продовжено на {days} днів.', reply_markup=saas_menu)
