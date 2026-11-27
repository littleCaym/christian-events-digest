import json
import sqlite3
import time

from analyze_db import DB_PATH, build_prompt
from test_pipeline import extract_events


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
            (-1001780247511, 4418),
        ).fetchone()
    finally:
        connection.close()

    if post is None:
        print("Пост 4418 не найден в базе.")
        return

    print("Проверяем пост:", post["url"])
    print("Символов в тексте:", len(post["text"]))
    print("База изменяться не будет.")

    started = time.perf_counter()

    try:
        result = extract_events(build_prompt(post))
        print(json.dumps(result, ensure_ascii=False, indent=2))

    except Exception as error:
        print(f"{type(error).__name__}: {error}")

    finally:
        print(f"Время: {time.perf_counter() - started:.1f} с")


if __name__ == "__main__":
    main()