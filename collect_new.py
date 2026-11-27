import asyncio
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from telethon import TelegramClient, utils


PROJECT_DIR = Path(__file__).resolve().parent
DB_PATH = PROJECT_DIR / "events.db"
load_dotenv(PROJECT_DIR / ".env")

MOSCOW = ZoneInfo("Europe/Moscow")
SETTLE_MINUTES = 3
MAX_PER_RUN = 200
INITIAL_LIMIT = 20


def group_messages(messages):
    groups = {}
    order = []

    for message in messages:
        key = (
            ("album", message.grouped_id)
            if message.grouped_id
            else ("single", message.id)
        )
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(message)

    return [groups[key] for key in order]


def build_post(channel_id, username, items):
    first = items[0]

    captions = []
    for item in items:
        text = (item.raw_text or "").strip()
        if text and text not in captions:
            captions.append(text)

    edit_dates = [i.edit_date for i in items if i.edit_date]

    return {
        "message_id": first.id,
        "published_at": first.date.astimezone(MOSCOW).isoformat(),
        "edited_at": max(edit_dates).isoformat() if edit_dates else None,
        "url": f"https://t.me/{username}/{first.id}",
        "text": "\n\n".join(captions),
        "has_media": int(any(i.media is not None for i in items)),
        "grouped_id": first.grouped_id,
    }


async def collect_channel(client, connection, channel_row):
    channel_id = channel_row["id"]
    username = channel_row["username"]

    if not username:
        print(f"Пропускаю {channel_row['title']}: нет username.")
        return 0

    last_in_posts = connection.execute(
        "SELECT COALESCE(MAX(message_id), 0) FROM posts WHERE channel_id = ?",
        (channel_id,),
    ).fetchone()[0]

    last_id = max(channel_row["last_collected_message_id"], last_in_posts)

    entity = await client.get_entity(username)

    if utils.get_peer_id(entity) != channel_id:
        print(f"Пропускаю @{username}: ID канала не совпал с базой.")
        return 0

    cutoff = datetime.now(timezone.utc) - timedelta(minutes=SETTLE_MINUTES)

    candidates = []

    if last_id == 0:
        async for message in client.iter_messages(entity, limit=INITIAL_LIMIT):
            candidates.append(message)
        candidates.reverse()
    else:
        async for message in client.iter_messages(
            entity,
            min_id=last_id,
            reverse=True,
            limit=MAX_PER_RUN,
        ):
            candidates.append(message)

    messages = []
    for message in candidates:
        if message.date > cutoff:
            break
        messages.append(message)

    added = 0

    with connection:
        for items in group_messages(messages):
            grouped_id = items[0].grouped_id

            if grouped_id:
                exists = connection.execute(
                    "SELECT 1 FROM posts WHERE channel_id = ? AND grouped_id = ?",
                    (channel_id, grouped_id),
                ).fetchone()
                if exists:
                    continue

            post = build_post(channel_id, username, items)

            cursor = connection.execute(
                """
                INSERT INTO posts (
                    channel_id, message_id, published_at, edited_at,
                    url, text, has_media, grouped_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(channel_id, message_id) DO NOTHING
                """,
                (
                    channel_id,
                    post["message_id"],
                    post["published_at"],
                    post["edited_at"],
                    post["url"],
                    post["text"],
                    post["has_media"],
                    post["grouped_id"],
                ),
            )
            added += cursor.rowcount

        if messages:
            connection.execute(
                """
                UPDATE channels
                SET last_collected_message_id = ?
                WHERE id = ?
                """,
                (messages[-1].id, channel_id),
            )

    print(
        f"{channel_row['title']}: прочитано сообщений {len(messages)}, "
        f"новых постов {added}"
    )
    return added


async def main():
    api_id = os.getenv("TELEGRAM_API_ID", "").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()

    if not api_id.isdigit() or not api_hash:
        print("Проверь TELEGRAM_API_ID и TELEGRAM_API_HASH в .env.")
        return

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    client = TelegramClient(
        str(PROJECT_DIR / "telegram_reader"),
        int(api_id),
        api_hash,
    )

    try:
        channels = connection.execute(
            "SELECT * FROM channels WHERE enabled = 1 ORDER BY id"
        ).fetchall()

        if not channels:
            print("В таблице channels нет включённых каналов.")
            return

        await client.start()

        total = 0
        for channel_row in channels:
            try:
                total += await collect_channel(client, connection, channel_row)
            except Exception as error:
                print(
                    f"Ошибка канала {channel_row['title']}: "
                    f"{type(error).__name__}: {error}"
                )

        print(f"\nВсего новых постов: {total}")

    finally:
        await client.disconnect()
        connection.close()


if __name__ == "__main__":
    asyncio.run(main())