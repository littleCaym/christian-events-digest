import asyncio
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from telethon import TelegramClient, utils


PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")

CHANNEL_USERNAME = "lestvitsa_sokol"
EXPECTED_CHANNEL_ID = -1001621858683
LIMIT = 30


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
        await client.start()

        channel = await client.get_entity(CHANNEL_USERNAME)
        channel_id = utils.get_peer_id(channel)

        if channel_id != EXPECTED_CHANNEL_ID:
            print(
                "ID канала не совпал с ожидаемым. "
                f"Ожидался {EXPECTED_CHANNEL_ID}, получен {channel_id}."
            )
            return

        print(f"Канал: {channel.title}")
        print(f"ID: {channel_id}\n")

        raw_messages = []

        async for message in client.iter_messages(channel, limit=LIMIT):
            raw_messages.append(message)

        raw_messages.sort(key=lambda m: m.id)

        groups = {}
        order = []

        for message in raw_messages:
            key = (
                ("album", message.grouped_id)
                if message.grouped_id
                else ("single", message.id)
            )
            if key not in groups:
                groups[key] = []
                order.append(key)
            groups[key].append(message)

        posts = []

        for key in order:
            items = groups[key]
            first = items[0]

            captions = []
            for item in items:
                text = (item.raw_text or "").strip()
                if text and text not in captions:
                    captions.append(text)
            text = "\n\n".join(captions)

            published_at = (
                first.date.astimezone(ZoneInfo("Europe/Moscow")).isoformat()
                if first.date else None
            )

            edit_dates = [i.edit_date for i in items if i.edit_date]
            edited_at = max(edit_dates).isoformat() if edit_dates else None

            post = {
                "channel_id": channel_id,
                "channel_title": channel.title,
                "channel_username": channel.username,
                "message_id": first.id,
                "published_at": published_at,
                "edited_at": edited_at,
                "url": (
                    f"https://t.me/{channel.username}/{first.id}"
                    if channel.username else None
                ),
                "text": text,
                "has_media": any(i.media is not None for i in items),
                "grouped_id": first.grouped_id,
            }
            posts.append(post)

            print(
                f"Сообщение {first.id} | {published_at} | "
                f"частей: {len(items)}"
            )
            print(post["url"])
            print(text if text else "[Сообщение без текста]")
            print("-" * 65)

        output_file = PROJECT_DIR / "posts_sample.json"
        output_file.write_text(
            json.dumps(posts, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        print(f"\nСохранено постов: {len(posts)}")
        print(f"Файл: {output_file.name}")

    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())