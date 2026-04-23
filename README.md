# Universal Father Bot — stage 7 all modules

Один універсальний Telegram-бот, який об'єднує:
- SaaS/клієнтів
- автопостинг у кілька каналів
- AI генерацію image/video
- transfer контенту між каналами/чатами

## Запуск
1. Скопіюй `.env.example` в `.env`
2. Заповни ключі і токен бота
3. Запусти `start_universal_bot.bat`

## Разова авторизація transfer
Для transfer-модуля один раз виконай:
```bash
python authorize_transfer.py
```
Після цього session-файл буде збережено локально і transfer почне працювати з меню бота.

## Карта коду
Дивись:
- `CODEMAP_UA.md`
- `MERGE_STATUS_UA.md`
