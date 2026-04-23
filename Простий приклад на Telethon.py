from telethon import TelegramClient

# Ваші облікові дані для Telegram (надається Telegram API)
api_id = 12345  # Приклад, замініть на ваш api_id
api_hash = 'abc123def456'  # Замініть на ваш api_hash

# Створюємо клієнта
client = TelegramClient('my_session', api_id, api_hash)

# Запускаємо клієнта
async def main():
    await client.start()
    print("Я підключився!")

    # Отримуємо інформацію про поточного користувача
    me = await client.get_me()
    print(f"Привіт, {me.first_name}! Це Telethon.")

# Запуск асинхронного коду
with client:
    client.loop.run_until_complete(main())