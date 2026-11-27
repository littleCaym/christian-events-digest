import json
import sqlite3
import sys
import time
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from publish_events import CHANNEL_ID, TOKEN, build_messages


DB_PATH = Path(__file__).resolve().parent / "events.db"
INCLUDE_PAST = "--include-past" in sys.argv
INCLUDE_UNKNOWN = "--include-unknown" in sys.argv
TEST_MODE = INCLUDE_PAST or INCLUDE_UNKNOWN


def parse_date(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def send_message(client, text):
    response = client.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={
            "chat_id": CHANNEL_ID,
            "text": text,
            "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True},
        },
    )
    data = response.json()

    if not data.get("ok"):
        raise RuntimeError(data.get("description", "Ошибка Telegram"))

    return data["result"]["message_id"]


def set_status(connection, event_id, status, message_ids=None, error=None):
    with connection:
        connection.execute(
            """
            UPDATE events
            SET publication_status = ?,
                telegram_message_ids_json = COALESCE(?, telegram_message_ids_json),
                publication_error = ?,
                sent_at = CASE WHEN ? = 'sent'
                    THEN CURRENT_TIMESTAMP ELSE sent_at END
            WHERE id = ?
            """,
            (
                status,
                json.dumps(message_ids) if message_ids else None,
                error,
                status,
                event_id,
            ),
        )


def main():
    if not TOKEN or not CHANNEL_ID:
        print("Проверь настройки Telegram в .env.")
        return

    today = datetime.now(ZoneInfo("Europe/Moscow")).date()

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    try:
        stuck = connection.execute(
            "SELECT COUNT(*) FROM events WHERE publication_status = 'sending'"
        ).fetchone()[0]

        if stuck:
            print(
                f"Внимание: {stuck} мероприятий в статусе 'sending'. "
                "Возможно, прошлая отправка оборвалась. Проверь канал "
                "и реши вручную, повторять ли их."
            )

        rows = connection.execute(
            """
            SELECT events.id AS event_id,
                   events.data_json,
                   posts.url,
                   posts.text,
                   channels.title AS channel_title
            FROM events
            JOIN posts ON posts.id = events.post_id
            JOIN channels ON channels.id = posts.channel_id
            WHERE events.publication_status = 'pending'
            ORDER BY posts.published_at, events.event_index
            """
        ).fetchall()

        selected = []
        skipped_past = 0
        skipped_unknown = 0

        for row in rows:
            event = json.loads(row["data_json"])
            event_date = parse_date(event.get("date"))

            if event_date and event_date < today and not INCLUDE_PAST:
                skipped_past += 1
                continue

            if event_date is None and not INCLUDE_UNKNOWN:
                skipped_unknown += 1
                continue

            source = {
                "channel_title": row["channel_title"],
                "url": row["url"],
                "text": row["text"],
            }
            selected.append((row["event_id"], event, source))

        print(f"Сегодня: {today}")
        print(f"Ожидают публикации: {len(rows)}")
        print(f"Пропущено как прошедшие: {skipped_past}")
        print(f"Пропущено без даты: {skipped_unknown}")
        print(f"К отправке: {len(selected)}")

        if TEST_MODE:
            print("ТЕСТОВЫЙ РЕЖИМ: статусы в базе меняться не будут.")

        if not selected:
            return

        for _, event, source in selected:
            mark = " ⚠ ПРОВЕРЬ ДАТУ" if event.get("date_warning") else ""
            print(
                f"  • {event.get('title')} | {event.get('date')} | "
                f"{source.get('url')}{mark}"
            )

        if input("\nОтправить? Введи да: ").strip().lower() != "да":
            print("Отправка отменена.")
            return

        with httpx.Client(timeout=30.0) as client:
            for event_id, event, source in selected:
                messages = build_messages(event, source)

                if TEST_MODE:
                    messages[0] = "ТЕСТ\n\n" + messages[0]
                else:
                    set_status(connection, event_id, "sending")

                sent_ids = []

                try:
                    for text in messages:
                        sent_ids.append(send_message(client, text))
                        time.sleep(1.2)

                    if not TEST_MODE:
                        set_status(connection, event_id, "sent", sent_ids)

                    print(f"Отправлено: {event.get('title')}")

                except httpx.RequestError:
                    print(
                        "Ошибка соединения. Событие осталось в статусе "
                        "'sending': проверь канал, чтобы не создать дубль."
                    )
                    return

                except Exception as error:
                    if not TEST_MODE:
                        set_status(
                            connection, event_id, "error",
                            sent_ids, f"{type(error).__name__}: {error}",
                        )
                    print(f"Ошибка: {error}")
                    return

    finally:
        connection.close()


if __name__ == "__main__":
    main()