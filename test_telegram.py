from pathlib import Path

import httpx
from dotenv import load_dotenv
import os


load_dotenv(Path(__file__).with_name(".env"))

token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
channel_id = os.getenv("TELEGRAM_CHANNEL_ID", "").strip()


def main():
    if not token or not channel_id:
        print("Заполни TELEGRAM_BOT_TOKEN и TELEGRAM_CHANNEL_ID в .env.")
        return

    text = (
        "Проверка подключения.\n\n"
        "Python на домашнем ПК успешно отправил сообщение в канал.\n"
        "Следующим шагом подключим результат обработки моделью."
    )

    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={
                    "chat_id": channel_id,
                    "text": text,
                },
            )
            data = response.json()

        if not data.get("ok"):
            print("Ошибка Telegram:", data.get("description"))
            return

        print("Сообщение отправлено.")
        print("ID сообщения:", data["result"]["message_id"])

    except httpx.RequestError:
        print(
            "Ошибка соединения с Telegram. "
            "Перед повторным запуском проверь канал: "
            "сообщение могло успеть отправиться."
        )
    except ValueError:
        print("Сервер вернул ответ не в формате JSON.")


if __name__ == "__main__":
    main()