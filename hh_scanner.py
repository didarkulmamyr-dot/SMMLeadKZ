
import json
import os
import requests
from pathlib import Path

BASE = Path(__file__).parent

TOKEN = os.getenv("BOT_TOKEN")
GROUP_ID = os.getenv("GROUP_ID")

if not TOKEN or not GROUP_ID:
    raise SystemExit("Ошибка: отсутствует BOT_TOKEN или GROUP_ID")

API = "https://api.hh.ru"
TELEGRAM_API = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

HEADERS = {
    "User-Agent": "SMMLeadKZ/1.0",
    "HH-User-Agent": "SMMLeadKZ/1.0 (vacancy search)"
}

# Ищем вакансии за последние сутки
KEYWORDS = [
    "SMM",
    "маркетолог",
    "контент-менеджер",
    "таргетолог",
    "digital-маркетолог",
    "специалист по рекламе",
    "руководитель маркетинга",
    "бренд-менеджер"
]

CITIES = ["Алматы", "Астана"]

SENT_FILE = BASE / "sent_hh.json"

if SENT_FILE.exists():
    sent = json.loads(SENT_FILE.read_text(encoding="utf-8"))
else:
    sent = []

sent = set(sent)

session = requests.Session()
session.headers.update(HEADERS)


def get_json(url, params=None):
    response = session.get(url, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def find_city(area, city_name):
    """Находит ID города в справочнике HH.kz."""
    if isinstance(area, dict):
        if area.get("name", "").lower() == city_name.lower():
            return area.get("id")

        for child in area.get("areas", []):
            result = find_city(child, city_name)
            if result:
                return result

    elif isinstance(area, list):
        for item in area:
            result = find_city(item, city_name)
            if result:
                return result

    return None


def get_city_ids():
    areas = get_json(f"{API}/areas", {"host": "hh.kz"})

    result = {}

    for city in CITIES:
        city_id = find_city(areas, city)

        if city_id:
            result[city] = city_id
            print(f"{city}: ID {city_id}")
        else:
            print(f"Не найден город: {city}")

    return result


def send_telegram(text):
    response = requests.post(
        TELEGRAM_API,
        data={
            "chat_id": GROUP_ID,
            "text": text,
            "disable_web_page_preview": True
        },
        timeout=30
    )

    data = response.json()

    if not data.get("ok"):
        print("Ошибка Telegram:", data.get("description"))
        return False

    return True


def format_salary(salary):
    if not salary:
        return "Не указана"

    currency = salary.get("currency") or ""
    salary_from = salary.get("from")
    salary_to = salary.get("to")

    if salary_from and salary_to:
        return f"{salary_from}–{salary_to} {currency}"

    if salary_from:
        return f"от {salary_from} {currency}"

    if salary_to:
        return f"до {salary_to} {currency}"

    return "Не указана"


def main():
    print("Начинаем поиск вакансий HH.kz")

    city_ids = get_city_ids()

    if not city_ids:
        print("Не удалось определить города.")
        return

    new_count = 0

    for city, city_id in city_ids.items():
        print(f"\nПроверяем город: {city}")

        for keyword in KEYWORDS:
            try:
                data = get_json(
                    f"{API}/vacancies",
                    params={
                        "text": keyword,
                        "area": city_id,
                        "host": "hh.kz",
                        "period": 1,
                        "per_page": 50,
                        "page": 0
                    }
                )

                for vacancy in data.get("items", []):
                    vacancy_id = str(vacancy.get("id", ""))

                    if not vacancy_id or vacancy_id in sent:
                        continue

                    employer = vacancy.get("employer") or {}
                    employer_name = employer.get("name", "Не указана")

                    message = (
                        "🆕 НОВАЯ ВАКАНСИЯ HH.KZ\n\n"
                        f"💼 Должность: {vacancy.get('name', '')}\n"
                        f"🏢 Компания: {employer_name}\n"
                        f"📍 Город: {city}\n"
                        f"🔎 Поиск: {keyword}\n"
                        f"💰 Зарплата: {format_salary(vacancy.get('salary'))}\n"
                        f"📅 Опубликована: {vacancy.get('published_at', '')}\n\n"
                        f"🔗 Открыть вакансию:\n"
                        f"{vacancy.get('alternate_url', '')}"
                    )

                    if send_telegram(message):
                        sent.add(vacancy_id)
                        new_count += 1

                        SENT_FILE.write_text(
                            json.dumps(
                                sorted(sent),
                                ensure_ascii=False,
                                indent=2
                            ),
                            encoding="utf-8"
                        )

                        print("Отправлена:", vacancy.get("name"))

            except Exception as error:
                print(f"Ошибка '{keyword}' / {city}: {error}")

    print("\n==============================")
    print("Новых вакансий:", new_count)
    print("Всего сохранено:", len(sent))
    print("==============================")


if __name__ == "__main__":
    main()
