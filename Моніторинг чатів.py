.
├── main.py           # Головний файл з кодом
├── config.py         # Конфігурації і налаштування
└── .env              # Секретні ключі (API ID і API Hash)
"""
Telegram API вимагає від тебе аутентифікації за допомогою пари ключів: API ID і API Hash. Ось як їх отримати:

Зайди на сайт https://my.telegram.org.
Авторизуйся за допомогою свого Telegram-акаунта.
Перейдіть у розділ API Development Tools.
Створи застосунок, вказавши довільну назву та платформу (можна вибрати Desktop).
У результаті ти отримаєш API ID і API Hash.
"""

#Моніторинг чатів
#Telethon можна використовувати для відстеження повідомлень у чатах, 
#наприклад, для фільтрації спаму або пошуку ключових слів. Уявіть, що ви створюєте "чатового шерифа", 
#який видаляє токсичні коментарі з групи
@client.on(events.NewMessage)
async def my_handler(event):
    if 'спам' in event.raw_text:
        await event.delete()
        await event.reply("Повідомлення видалено: у ньому знайдено спам.")
 


 
#Створення системи сповіщень
#Telethon може надсилати сповіщення, наприклад, у разі нових повідомлень у вашому важливому каналі.
async def main():
    channel = await client.get_entity('my_important_channel')
    async for message in client.iter_messages(channel):
        print(f"Нове повідомлення: {message.text}")



#Розсилка повідомлень
#Автоматизована розсилка повідомлень по базі контактів може бути корисною для маркетингу (не для спаму, ок?).
async def main():
    contacts = await client.get_contacts()
    for contact in contacts:
        await client.send_message(contact, "Привіт! Це важливе повідомлення.")
#







#
#
#