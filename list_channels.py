import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient


PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")


async def main():
    api_id = os.getenv("TELEGRAM_API_ID", "").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()

    if not api_id.isdigit() or not api_hash:
        print("Проверь TELEGRAM_API_ID и TELEGRAM_API_HASH в .env.")
        return

    client = TelegramClient(
        str(PROJECT_DIR / "telegram_reader"),
        int(api_id),
        api_hash,
    )

    try:
        print("Подключение к Telegram...")

        await client.start()

        print("\nАвторизация успешна.")
        print("Каналы, доступные твоему аккаунту:\n")

        count = 0

        async for dialog in client.iter_dialogs():
            if not getattr(dialog.entity, "broadcast", False):
                continue

            count += 1
            username = getattr(dialog.entity, "username", None)

            print(f"Название: {dialog.name}")
            print(f"ID: {dialog.id}")

            if username:
                print(f"Username: @{username}")
            else:
                print("Username: отсутствует")

            print("-" * 45)

        print(f"\nВсего найдено каналов: {count}")

    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())