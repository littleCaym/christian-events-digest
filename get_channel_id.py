from pathlib import Path

import httpx
from dotenv import load_dotenv
import os


load_dotenv(Path(__file__).with_name(".env"))
token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()


def main():
    if not token:
        print("В файле .env не заполнен TELEGRAM_BOT_TOKEN.")
        return

    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"https://api.telegram.org/bot{token}/getUpdates",
                json={
                    "allowed_updates": ["channel_post"],
                    "timeout": 0,
                },
            )
            data = response.json()

        if not data.get("ok"):
            print("Ошибка Telegram:", data.get("description"))
            return

        channels = {}

        for update in data.get("result", []):
            post = update.get("channel_post")
            if not post:
                continue

            chat = post["chat"]
            channels[chat["id"]] = chat.get("title", "Без названия")

        if not channels:
            print(
                "Публикации каналов не найдены. "
                "Опубликуй новый пост в канале от себя "
                "и повтори запуск."
            )
            return

        for channel_id, title in channels.items():
            print(f"Канал: {title}")
            print(f"ID: {channel_id}")
            print()

    except httpx.RequestError:
        print("Не удалось подключиться к Telegram. Проверь интернет.")
    except ValueError:
        print("Сервер вернул ответ не в формате JSON.")


if __name__ == "__main__":
    main()