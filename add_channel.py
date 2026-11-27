import asyncio
import os
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient, utils


PROJECT_DIR = Path(__file__).resolve().parent
DB_PATH = PROJECT_DIR / "events.db"
load_dotenv(PROJECT_DIR / ".env")


async def main():
    if len(sys.argv) > 1:
        username = sys.argv[1]
    else:
        username = input("Username канала: ")

    username = username.strip().lstrip("@")

    api_id = os.getenv("TELEGRAM_API_ID", "").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()

    if not username or not api_id.isdigit() or not api_hash:
        print("Укажи username и проверь TELEGRAM_API_ID / TELEGRAM_API_HASH.")
        return

    client = TelegramClient(
        str(PROJECT_DIR / "telegram_reader"),
        int(api_id),
        api_hash,
    )

    try:
        await client.start()
        entity = await client.get_entity(username)

        if not getattr(entity, "broadcast", False):
            print("Это не канал. Добавлять можно только каналы.")
            return

        channel_id = utils.get_peer_id(entity)

        connection = sqlite3.connect(DB_PATH)
        try:
            with connection:
                connection.execute(
                    """
                    INSERT INTO channels (id, username, title, enabled)
                    VALUES (?, ?, ?, 1)
                    ON CONFLICT(id) DO UPDATE SET
                        username = excluded.username,
                        title = excluded.title,
                        enabled = 1
                    """,
                    (channel_id, entity.username, entity.title),
                )
        finally:
            connection.close()

        print(f"Канал добавлен: {entity.title}")
        print(f"ID: {channel_id}")
        print(f"Username: @{entity.username}")

    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())