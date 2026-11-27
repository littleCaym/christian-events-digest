import json
import sqlite3
import time

from analyze_db import (
    DB_PATH,
    build_prompt,
    normalize_event,
    normalize_text,
)
from test_pipeline import extract_events


CHANNEL_ID = -1001718703434
MESSAGE_ID = 3649


def main():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    try:
        post = connection.execute(
            """
            SELECT *
            FROM posts
            WHERE channel_id = ? AND message_id = ?
            """,
            (CHANNEL_ID, MESSAGE_ID),
        ).fetchone()
    finally:
        connection.close()

    if post is None:
        print("Пост не найден в базе.")
        return

    print("Проверяем пост:", post["url"])
    print("Дата публикации:", post["published_at"])
    print("База изменяться не будет.")

    started = time.perf_counter()

    try:
        result = extract_events(build_prompt(post))
        text = normalize_text(post["text"])

        events = [
            normalize_event(event, text)
            for event in result["events"]
        ]

        print(json.dumps(events, ensure_ascii=False, indent=2))

        for event in events:
            print(
                f"\n{event['title']} | дата: {event.get('date')} | "
                f"предупреждение: {event.get('date_warning', False)}"
            )

    except Exception as error:
        print(f"{type(error).__name__}: {error}")

    finally:
        print(f"\nВремя: {time.perf_counter() - started:.1f} с")


if __name__ == "__main__":
    main()