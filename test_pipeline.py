import json
import os
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

from test_llm import BASE_URL, MODEL, POST, SYSTEM_PROMPT


PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID", "").strip()

EVENT_PROPERTIES = {
    "title": {"type": "string"},
    "date": {"type": ["string", "null"]},
    "time": {"type": ["string", "null"]},
    "city": {"type": ["string", "null"]},
    "venue": {"type": ["string", "null"]},
    "address": {"type": ["string", "null"]},
    "price_rub": {"type": ["number", "null"], "minimum": 0},
    "price_evidence": {"type": ["string", "null"]},
    "registration_required": {"type": ["boolean", "null"]},
    "registration_url": {"type": ["string", "null"]},
}

SCHEMA = {
    "type": "object",
    "properties": {
        "events": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": EVENT_PROPERTIES,
                "required": list(EVENT_PROPERTIES),
                "additionalProperties": False,
            },
        }
    },
    "required": ["events"],
    "additionalProperties": False,
}


def extract_events(post_text=POST):
    prompt = SYSTEM_PROMPT + """
Дополнительные правила:
- Для каждого мероприятия добавь поле price_evidence.
- price_evidence — точная цитата из публикации, подтверждающая
  стоимость именно этого мероприятия.
- Если стоимость не указана явно, верни одновременно:
  price_rub = null и price_evidence = null.
- Отсутствие цены НЕ означает бесплатное участие.
- Не определяй цену по типу мероприятия, организатору или месту.
- price_rub = 0 допустимо только при явном указании бесплатного
  участия, подтверждённом цитатой.
- «Пожертвование», «донат», «уточняйте стоимость» не означают бесплатно.
- Неизвестная необходимость регистрации — null.
"""

    with httpx.Client(timeout=600.0, trust_env=False) as client:
        response = client.post(
            f"{BASE_URL}/chat/completions",
            json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": post_text},
                ],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "events_response",
                        "strict": True,
                        "schema": SCHEMA,
                    },
                },
                "temperature": 0,
                "max_tokens": 1800,
                "stream": False,
            },
        )

        if response.is_error:
            raise RuntimeError(
                f"LM Studio: HTTP {response.status_code}\n{response.text}"
            )

        result = response.json()

    choice = result["choices"][0]

    if choice.get("finish_reason") == "length":
        raise RuntimeError(
            "Ответ модели обрезан по лимиту токенов. Отправка отменена."
        )

    return json.loads(choice["message"]["content"])


def format_event(event, number):
    price = event["price_rub"]

    if price is None:
        price_text = "не указана"
    elif price == 0:
        price_text = "бесплатно"
    else:
        price_text = f"{price:g} руб."

    registration = event["registration_required"]

    if registration is True:
        registration_text = "нужна"
    elif registration is False:
        registration_text = "не нужна"
    else:
        registration_text = "не указано"

    def value(field):
        return event.get(field) or "не указано"

    return (
        f"{number}. {event['title']}\n"
        f"Дата: {value('date')}\n"
        f"Время: {value('time')}\n"
        f"Город: {value('city')}\n"
        f"Место: {value('venue')}\n"
        f"Адрес: {value('address')}\n"
        f"Стоимость: {price_text}\n"
        f"Регистрация: {registration_text}\n"
        f"Ссылка регистрации: {value('registration_url')}"
    )


def send_message(text):
    with httpx.Client(timeout=30.0) as client:
        try:
            response = client.post(
                f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                json={
                    "chat_id": CHANNEL_ID,
                    "text": text,
                },
            )
        except httpx.RequestError:
            raise RuntimeError(
                "Ошибка соединения с Telegram. Перед повторным запуском "
                "проверь канал: сообщение могло успеть отправиться."
            ) from None

    data = response.json()

    if not data.get("ok"):
        raise RuntimeError(
            f"Telegram: {data.get('description', 'неизвестная ошибка')}"
        )


def main():
    if not TOKEN or not CHANNEL_ID:
        print("Заполни TELEGRAM_BOT_TOKEN и TELEGRAM_CHANNEL_ID в .env.")
        return

    print("Передаю тестовый пост локальной модели...")
    started = time.perf_counter()

    try:
        result = extract_events()

        print(f"Ответ получен за {time.perf_counter() - started:.1f} с")
        print(json.dumps(result, ensure_ascii=False, indent=2))

        if not result["events"]:
            print("Мероприятия не найдены. Отправлять нечего.")
            return

        blocks = [
            format_event(event, number)
            for number, event in enumerate(result["events"], start=1)
        ]

        text = (
            "ТЕСТОВАЯ СВОДКА — вымышленный анонс\n\n"
            + "\n\n".join(blocks)
        )

        print("\n--- Предпросмотр сообщения ---\n")
        print(text)

        answer = input("\nОтправить в канал? Введи да: ").strip().lower()

        if answer != "да":
            print("Отправка отменена.")
            return

        for block in blocks:
            send_message("ТЕСТ — вымышленный анонс\n\n" + block)

        print("Сводка отправлена в Telegram.")

    except httpx.RequestError:
        print("Не удалось подключиться к LM Studio. Проверь локальный сервер.")
    except (RuntimeError, ValueError, KeyError, TypeError) as error:
        print(f"Ошибка: {error}")


if __name__ == "__main__":
    main()