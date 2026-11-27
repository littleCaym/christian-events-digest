import subprocess
import sys
from pathlib import Path

import httpx


PROJECT_DIR = Path(__file__).resolve().parent
PYTHON = sys.executable
LM_STUDIO_URL = "http://127.0.0.1:1234/v1/models"


def run_step(title, script, *args):
    print(f"\n=== {title} ===")

    result = subprocess.run(
        [PYTHON, str(PROJECT_DIR / script), *args],
        cwd=PROJECT_DIR,
    )

    if result.returncode != 0:
        print(f"Шаг «{title}» завершился с кодом {result.returncode}.")
        return False

    return True


def lm_studio_ready():
    try:
        response = httpx.get(LM_STUDIO_URL, timeout=5.0, trust_env=False)
        return response.status_code == 200
    except httpx.RequestError:
        return False


def main():
    no_publish = "--no-publish" in sys.argv

    if not run_step("1. Сбор новых постов", "collect_new.py"):
        return

    if not lm_studio_ready():
        print(
            "\nLM Studio недоступен на порту 1234. "
            "Запусти сервер и загрузи модель, затем повтори запуск."
        )
        return

    if not run_step("2. Извлечение мероприятий", "analyze_db.py"):
        return

    if no_publish:
        print("\nПубликация пропущена (--no-publish).")
        return

    run_step("3. Публикация", "publish_db.py")


if __name__ == "__main__":
    main()