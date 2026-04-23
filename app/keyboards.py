from __future__ import annotations
"""Усі reply-клавіатури універсального бота.

Що редагувати тут:
- тексти кнопок
- кольорові емодзі
- порядок кнопок у меню

Якщо хочеш змінити інтерфейс — найчастіше достатньо змінити саме цей файл.
"""

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

home_button = KeyboardButton(text='🏠 Головне меню')
back_button = KeyboardButton(text='🔙 Назад')
cancel_button = KeyboardButton(text='❌ Скасувати')

main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text='🌈 ГОЛОВНЕ МЕНЮ')],
        [KeyboardButton(text='📤 Автопостинг'), KeyboardButton(text='🎨 AI медіа')],
        [KeyboardButton(text='🔁 Перенос контенту'), KeyboardButton(text='📦 SaaS')],
        [KeyboardButton(text='📊 Статус системи'), KeyboardButton(text='❓ Допомога')],
    ],
    resize_keyboard=True,
)

autopost_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text='🟢➕ Створити профіль'), KeyboardButton(text='🟦📋 Список профілів')],
        [KeyboardButton(text='🟡▶️ Увімк/вимк профіль'), KeyboardButton(text='🟣🚀 Надіслати профіль зараз')],
        [KeyboardButton(text='🔵🧾 Інфо профілю'), KeyboardButton(text='🔴🗑 Видалити профіль')],
        [KeyboardButton(text='🧲📥 Імпорт старих ботів')],
        [back_button, home_button],
    ],
    resize_keyboard=True,
)

ai_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text='🖼️ Створити зображення'), KeyboardButton(text='🎬 Створити відео')],
        [KeyboardButton(text='🗂️ Мої AI задачі'), KeyboardButton(text='🧪 Статус AI провайдерів')],
        [KeyboardButton(text='📥 AI → профіль')],
        [back_button, home_button],
    ],
    resize_keyboard=True,
)

transfer_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text='🟢➕ Нова задача переносу'), KeyboardButton(text='🟦📋 Мої transfer задачі')],
        [KeyboardButton(text='🟣🚀 Запустити transfer'), KeyboardButton(text='🟥⏹ Зупинити transfer')],
        [KeyboardButton(text='🔵🧾 Інфо transfer'), KeyboardButton(text='🧪 Статус transfer модуля')],
        [back_button, home_button],
    ],
    resize_keyboard=True,
)

saas_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text='🟢➕ Новий SaaS клієнт'), KeyboardButton(text='🟦📋 Мої SaaS клієнти')],
        [KeyboardButton(text='🟡▶️ Активувати/призупинити SaaS'), KeyboardButton(text='🔵🧾 Інфо SaaS клієнта')],
        [KeyboardButton(text='➕ Продoвжити SaaS'), KeyboardButton(text='🧪 Статус SaaS модуля')],
        [back_button, home_button],
    ],
    resize_keyboard=True,
)

mode_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text='alternate_photo_video')],
        [KeyboardButton(text='photo_only'), KeyboardButton(text='video_only')],
        [KeyboardButton(text='mixed_random')],
        [cancel_button, home_button],
    ],
    resize_keyboard=True,
    one_time_keyboard=True,
)

cancel_only_menu = ReplyKeyboardMarkup(
    keyboard=[[cancel_button, home_button]],
    resize_keyboard=True,
)
