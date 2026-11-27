import json
import sqlite3
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
DB_PATH = PROJECT_DIR / "events.db"
INPUT_PATH = PROJECT_DIR / "posts_sample.json"


def main():
    if not DB_PATH.exists():
        print("Не найдена events.db. Сначала запусти init_db.py.")
        return

    if not INPUT_PATH.exists():
        print("Не найден posts_sample.json. Сначала запусти read_channel.py.")
        return

    posts = json.loads(INPUT_PATH.read_text(encoding="utf-8"))

    if not isinstance(posts, list):
        print("Ожидался JSON-массив постов.")
        return

    added = 0
    skipped = 0

    connection = sqlite3.connect(DB_PATH)

    try:
        connection.execute("PRAGMA foreign_keys = ON")

        with connection:
            for post in posts:
                connection.execute(
                    """
                    INSERT INTO channels (id, username, title)
                    VALUES (?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        username = excluded.username,
                        title = excluded.title
                    """,
                    (
                        post["channel_id"],
                        post.get("channel_username"),
                        post.get("channel_title"),
                    ),
                )

                cursor = connection.execute(
                    """
                    INSERT INTO posts (
                        channel_id,
                        message_id,
                        published_at,
                        edited_at,
                        url,
                        text,
                        has_media,
                        grouped_id
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(channel_id, message_id) DO NOTHING
                    """,
                    (
                        post["channel_id"],
                        post["message_id"],
                        post.get("published_at"),
                        post.get("edited_at"),
                        post.get("url"),
                        post.get("text") or "",
                        int(bool(post.get("has_media"))),
                        post.get("grouped_id"),
                    ),
                )

                if cursor.rowcount == 1:
                    added += 1
                else:
                    skipped += 1

        total = connection.execute(
            "SELECT COUNT(*) FROM posts"
        ).fetchone()[0]

        statuses = connection.execute(
            """
            SELECT processing_status, COUNT(*)
            FROM posts
            GROUP BY processing_status
            ORDER BY processing_status
            """
        ).fetchall()

        print(f"Прочитано из файла: {len(posts)}")
        print(f"Добавлено новых постов: {added}")
        print(f"Уже были в базе: {skipped}")
        print(f"Всего постов в базе: {total}")

        print("\nСостояния обработки:")
        for status, count in statuses:
            print(f"  {status}: {count}")

    finally:
        connection.close()


if __name__ == "__main__":
    main()