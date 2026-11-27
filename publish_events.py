import json
import os
import time
from html import escape
from pathlib import Path

import httpx
from dotenv import load_dotenv


PROJECT_DIR = Path(__file__).resolve().parent
load_dotenv(PROJECT_DIR / ".env")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID", "").strip()


def text_value(value):
    return escape(str(value)) if value is not None else "не указано"


def message_length(text):
    return len(text.encode("utf-16-le")) // 2


def format_card(event, source):
    original = source.get("text", "")
    price = event.get("price_rub")
    evidence = event.get("price_evidence")

    # Без проверяемой цитаты цену не публикуем.
    evidence_found = (
        isinstance(evidence, str)
        and bool(evidence.strip())
        and evidence in original
    )

    if price is None or not evidence_found:
        price_text = "не указана"
    elif price == 0:
        price_text = "бесплатно"
    else:
        price_text = f"{price:g} руб."

    registration = event.get("registration_required")

    if registration is True:
        registration_text = "нужна"
    elif registration is False:
        registration_text = "не нужна"
    else:
        registration_text = "не указано"

    lines = [
        f"<b>{text_value(event.get('title'))}</b>",
        "",
        f"Дата: {text_value(event.get('date'))}",
        f"Время: {text_value(event.get('time'))}",
        f"Город: {text_value(event.get('city'))}",
        f"Место: {text_value(event.get('venue'))}",
        f"Адрес: {text_value(event.get('address'))}",
        f"Стоимость: {escape(price_text)}",
        f"Регистрация: {registration_text}",
    ]

    if event.get("registration_url"):
        lines.append(
            "Регистрация по ссылке: "
            + text_value(event["registration_url"])
        )

    if event.get("date_warning"):
        lines.append("")
        lines.append(
            "⚠️ Дату стоит проверить по оригиналу: "
            "день недели в тексте не совпадает с датой."
        )

    lines.extend([
        "",
        f"Источник: {text_value(source.get('channel_title'))}",
    ])

    if source.get("url"):
        lines.append(
            f'<a href="{escape(source["url"], quote=True)}">'
            "Открыть оригинальный пост</a>"
        )

    if price is not None and evidence_found:
        lines.append(
            f"Основание стоимости: «{escape(evidence)}»"
        )

    return "\n".join(lines)


def build_messages(event, source):
    card = format_card(event, source)
    original = source.get("text", "").strip()

    if not original:
        return [card]

    quote = (
        "<b>Исходный пост</b>\n"
        f"<blockquote expandable>{escape(original)}</blockquote>"
    )

    combined = card + "\n\n" + quote

    # Считаем с разметкой: это более строгий запас к лимиту.
    if message_length(combined) <= 4000:
        return [combined]

    messages = [card]

    # 1500 Unicode-символов — максимум 3000 UTF-16 единиц.
    chunks = [
        original[index:index + 1500]
        for index in range(0, len(original), 1500)
    ]

    for number, chunk in enumerate(chunks, start=1):
        messages.append(
            f"<b>Исходный пост — часть {number}/{len(chunks)}</b>\n"
            f"<blockquote expandable>{escape(chunk)}</blockquote>"
        )

    return messages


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


def main():
    if not TOKEN or not CHANNEL_ID:
        print("Проверь настройки Telegram в .env.")
        return

    input_file = PROJECT_DIR / "events_sample.json"

    if not input_file.exists():
        print("Сначала запусти analyze_posts.py.")
        return

    results = json.loads(input_file.read_text(encoding="utf-8"))
    messages = []
    events_count = 0

    for result in results:
        if result.get("status") != "processed":
            continue

        source = result["source"]

        for event in result.get("events", []):
            events_count += 1

            print(f"\nМероприятие: {event.get('title')}")
            print(f"Цена модели: {event.get('price_rub')}")
            print(f"Подтверждение: {event.get('price_evidence')}")
            print(f"Источник: {source.get('url')}")

            messages.extend(build_messages(event, source))

    if not messages:
        print("Мероприятий для отправки нет.")
        return

    print(f"\nМероприятий: {events_count}")
    print(f"Сообщений для отправки: {len(messages)}")
    print("Каждый запуск повторно публикует выбранные мероприятия.")

    if input("Отправить? Введи да: ").strip().lower() != "да":
        print("Отправка отменена.")
        return

    sent = 0

    try:
        with httpx.Client(timeout=30.0) as client:
            for message in messages:
                send_message(client, message)
                sent += 1
                time.sleep(1.2)

        print(f"Отправлено сообщений: {sent}")

    except httpx.RequestError:
        print(
            "Ошибка соединения. Проверь канал перед повторным запуском: "
            "последнее сообщение могло успеть отправиться."
        )
        print(f"Подтверждённых отправок: {sent}")

    except (RuntimeError, ValueError) as error:
        print(f"Ошибка: {error}")
        print(f"Подтверждённых отправок: {sent}")


if __name__ == "__main__":
    main()