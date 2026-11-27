import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "events.db"
CHANNEL_ID = -1001621858683
MESSAGE_IDS = [8974]


def main():
    marks = ",".join("?" for _ in MESSAGE_IDS)
    params = [CHANNEL_ID, *MESSAGE_IDS]

    connection = sqlite3.connect(DB_PATH)

    try:
        with connection:
            deleted = connection.execute(
                f"""
                DELETE FROM events
                WHERE publication_status = 'pending'
                  AND post_id IN (
                      SELECT id FROM posts
                      WHERE channel_id = ? AND message_id IN ({marks})
                  )
                """,
                params,
            ).rowcount

            reset = connection.execute(
                f"""
                UPDATE posts
                SET processing_status = 'pending',
                    processing_error = NULL
                WHERE channel_id = ?
                  AND message_id IN ({marks})
                  AND NOT EXISTS (
                      SELECT 1 FROM events WHERE events.post_id = posts.id
                  )
                """,
                params,
            ).rowcount

        print(f"Удалено неопубликованных мероприятий: {deleted}")
        print(f"Постов возвращено в очередь: {reset}")

    finally:
        connection.close()


if __name__ == "__main__":
    main()