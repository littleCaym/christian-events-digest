import sqlite3
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
DB_PATH = PROJECT_DIR / "events.db"


def main():
    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("PRAGMA foreign_keys = ON")

        connection.executescript("""
            CREATE TABLE IF NOT EXISTS channels (
                id INTEGER PRIMARY KEY,
                username TEXT,
                title TEXT,
                enabled INTEGER NOT NULL DEFAULT 1
                    CHECK (enabled IN (0, 1)),
                last_collected_message_id INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY,
                channel_id INTEGER NOT NULL,
                message_id INTEGER NOT NULL,
                published_at TEXT,
                edited_at TEXT,
                url TEXT,
                text TEXT NOT NULL DEFAULT '',
                has_media INTEGER NOT NULL DEFAULT 0,
                grouped_id INTEGER,
                processing_status TEXT NOT NULL DEFAULT 'pending'
                    CHECK (
                        processing_status IN (
                            'pending', 'processed', 'no_text', 'error'
                        )
                    ),
                processing_error TEXT,
                collected_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (channel_id) REFERENCES channels(id),
                UNIQUE (channel_id, message_id)
            );

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY,
                post_id INTEGER NOT NULL,
                event_index INTEGER NOT NULL,
                data_json TEXT NOT NULL,
                publication_status TEXT NOT NULL DEFAULT 'pending'
                    CHECK (
                        publication_status IN (
                            'pending', 'sending', 'sent', 'error'
                        )
                    ),
                telegram_message_ids_json TEXT,
                publication_error TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                sent_at TEXT,

                FOREIGN KEY (post_id) REFERENCES posts(id),
                UNIQUE (post_id, event_index)
            );
        """)

        tables = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            ORDER BY name
        """).fetchall()

    print(f"База готова: {DB_PATH.name}")
    print("Таблицы:", ", ".join(row[0] for row in tables))


if __name__ == "__main__":
    main()