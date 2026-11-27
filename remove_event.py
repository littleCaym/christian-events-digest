import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "events.db"
CHANNEL_ID = -1001621858683
MESSAGE_ID = 8975


def main():
    connection = sqlite3.connect(DB_PATH)

    try:
        with connection:
            cursor = connection.execute(
                """
                DELETE FROM events
                WHERE publication_status = 'pending'
                  AND post_id IN (
                      SELECT id FROM posts
                      WHERE channel_id = ? AND message_id = ?
                  )
                """,
                (CHANNEL_ID, MESSAGE_ID),
            )

        print(f"Удалено мероприятий: {cursor.rowcount}")

    finally:
        connection.close()


if __name__ == "__main__":
    main()