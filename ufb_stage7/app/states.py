"""FSM-стани універсального бота.

Тут описані всі сценарії, де бот чекає кілька повідомлень поспіль:
- створення профілю автопостингу
- створення transfer-задачі
- створення SaaS-клієнта
- AI prompt-и і прив'язка AI-результату до профілю
- імпорт legacy-ботів
"""

from aiogram.fsm.state import State, StatesGroup


class NewAutopostProfile(StatesGroup):
    """Кроки майстра створення профілю автопостингу."""
    name = State()
    channel_id = State()
    photo_folder = State()
    video_folder = State()
    interval_minutes = State()
    publish_mode = State()
    caption = State()


class ManageAutopostProfile(StatesGroup):
    """Стан для операцій над уже створеним профілем."""
    toggle_id = State()
    send_id = State()
    delete_id = State()
    info_id = State()


class NewTransferTask(StatesGroup):
    """Кроки майстра створення transfer-задачі."""
    source_chat = State()
    target_chat = State()
    message_limit = State()
    run_id = State()
    stop_id = State()
    info_id = State()


class NewSaasClient(StatesGroup):
    """Створення нового SaaS-клієнта."""
    client_name = State()
    bot_token = State()
    plan_days = State()
    notes = State()
    info_id = State()
    toggle_id = State()
    extend_payload = State()


class NewAiJob(StatesGroup):
    """Prompt-и для AI image/video задач."""
    image_prompt = State()
    video_prompt = State()
    attach_to_profile = State()


class ImportLegacyProfiles(StatesGroup):
    """Ввід шляху до папки зі старими ботами."""
    root_path = State()
