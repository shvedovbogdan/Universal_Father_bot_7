# CODEMAP_UA.md

Коротка карта проєкту універсального бота.

## Точка входу
- `main.py` — запускає бота, підключає роутери модулів і стартує scheduler автопостингу.
- `launcher.py` — створює venv, ставить пакети й запускає `main.py`.
- `authorize_transfer.py` — разова авторизація Telethon session для transfer-модуля.

## Конфіг і база
- `app/config.py` — читає `.env` і формує `Settings`.
- `app/db.py` — усі таблиці SQLite і методи роботи з даними.

## Меню і стани
- `app/keyboards.py` — усі reply-клавіатури.
- `app/states.py` — FSM-стани для сценаріїв введення.

## Модулі та де правити код
### Загальна навігація
- `app/handlers/common.py`
  - `/start`
  - help
  - головне меню
  - переходи між розділами

### Автопостинг
- `app/handlers/autopost.py`
  - створення профілів
  - список/інфо/видалення/ручна відправка
  - імпорт старих ботів
- `app/services/autopost_service.py`
  - вибір файлу
  - антиповтор
  - реальна відправка фото/відео
  - scheduler_loop

### AI медіа
- `app/handlers/ai_media.py`
  - `/gen_image`
  - `/gen_video`
  - список задач
  - `AI -> профіль`
- `app/services/ai_service.py`
  - перевірка ключів
  - вибір провайдера
  - генерація image/video
  - доставка результату назад у Telegram

### Transfer
- `app/handlers/transfer.py`
  - створення transfer task
  - запуск / зупинка / інфо
- `app/services/transfer_service.py`
  - Telethon client
  - реальний перенос повідомлень
  - фонова задача з прогресом

### SaaS
- `app/handlers/saas.py`
  - створення клієнтів
  - статуси active/suspended
  - продовження плану
  - інфо клієнта

## Що редагується найчастіше
- тексти кнопок: `app/keyboards.py`
- тексти відповідей: `app/handlers/*.py`
- логіка відправки постів: `app/services/autopost_service.py`
- логіка генерації: `app/services/ai_service.py`
- логіка переносу: `app/services/transfer_service.py`
- структура БД: `app/db.py`

## Важливе
- Усі модулі тепер лежать окремо, щоб ти міг правити їх незалежно.
- Якщо хочеш додати новий модуль — роби новий `handler` + `service` + записи в БД за потреби.
