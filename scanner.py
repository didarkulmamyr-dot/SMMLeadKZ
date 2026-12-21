
import os
import json
import re
import time
import requests

from pathlib import Path
from dotenv import load_dotenv
from bs4 import BeautifulSoup

from whatsapp import (
    find_phones,
    make_message,
    make_whatsapp_link
)

BASE = Path(__file__).parent

load_dotenv(BASE / ".env")

TOKEN = os.getenv("BOT_TOKEN")
GROUP_ID = os.getenv("GROUP_ID")

if not TOKEN or not GROUP_ID:
    raise SystemExit("Ошибка: отсутствует BOT_TOKEN или GROUP_ID")

# Telegram
TELEGRAM_API = (
    "https://api.telegram.org/bot"
    + TOKEN
    + "/sendMessage"
)

# Файлы проекта
KEYWORDS_FILE = BASE / "keywords.txt"
CHANNELS_FILE = BASE / "channels.txt"
SENT_FILE = BASE / "sent_posts.json"

# Загрузка ключевых слов
keywords = [
    x.strip().lower()
    for x in KEYWORDS_FILE.read_text(encoding="utf-8").splitlines()
    if x.strip()
]

# Загрузка каналов
channels = [
    x.strip().replace("@", "")
    for x in CHANNELS_FILE.read_text(encoding="utf-8").splitlines()
    if x.strip()
]

# База отправленных публикаций
if SENT_FILE.exists():
    sent_data = json.loads(
        SENT_FILE.read_text(encoding="utf-8")
    )
else:
    sent_data = []

sent = set(str(x) for x in sent_data)

# HTTP-сессия
session = requests.Session()

session.headers.update({
    "User-Agent": "Mozilla/5.0"
})


def normalize(text):
    """Нормализация текста."""
    return (text or "").lower().replace("ё", "е")


# Города, которые принимаем
TARGET_CITIES = {
    "Алматы": re.compile(
        r"(?<![а-яa-z])"
        r"(?:алматы(?:да|дан|га|ге|нын|ны|не|мен)?|"
        r"алмате|алмату|almaty)"
        r"(?![а-яa-z])"
    ),

    "Астана": re.compile(
        r"(?<![а-яa-z])"
        r"(?:астана(?:да|дан|га|ге|нын|ны|не|мен)?|"
        r"астане|астану|астаны|астаной|"
        r"astana|нур-султан|нур султан)"
        r"(?![а-яa-z])"
    )
}


# Российские города и географические обозначения
RUSSIA_PATTERNS = [
    r"россия",
    r"российская федерация",
    r"(?<![а-яa-z])рф(?![а-яa-z])",
    r"москва",
    r"москве",
    r"московская область",
    r"санкт-петербург",
    r"санкт петербург",
    r"петербург",
    r"питер",
    r"(?<![а-яa-z])спб(?![а-яa-z])",
    r"ленинградская область",
    r"екатеринбург",
    r"новосибирск",
    r"казань",
    r"краснодар",
    r"ростов-на-дону",
    r"самара",
    r"нижний новгород",
    r"челябинск",
    r"омск",
    r"пермь",
    r"уфа",
    r"воронеж",
    r"волгоград",
    r"красноярск",
    r"иркутск",
    r"тюмень",
    r"барнаул",
    r"владивосток",
    r"хабаровск",
    r"калининград",
    r"сочи",
    r"тула",
    r"рязань",
    r"ярославль",
    r"липецк",
    r"белгород",
    r"мурманск",
    r"архангельск",
    r"петрозаводск",
    r"сургут",
    r"нижневартовск",
    r"томск",
    r"кемерово",
    r"новокузнецк",
    r"оренбург",
    r"пенза",
    r"курск",
    r"брянск",
    r"тверь",
    r"иваново",
    r"владимир",
    r"калуга"
]

RUSSIA_REGEX = [
    re.compile(pattern)
    for pattern in RUSSIA_PATTERNS
]


# Другие города Казахстана
OTHER_KZ_CITIES = [
    "шымкент",
    "караганда",
    "актобе",
    "атырау",
    "актау",
    "павлодар",
    "усть-каменогорск",
    "семей",
    "костанай",
    "кызылорда",
    "тараз",
    "петропавловск",
    "уральск",
    "кокшетау",
    "туркестан",
    "талдыкорган"
]


def has_other_kz_city(text):
    for city in OTHER_KZ_CITIES:
        pattern = (
            r"(?<![а-яa-z])"
            + re.escape(city)
            + r"(?![а-яa-z])"
        )

        if re.search(pattern, text):
            return city

    return None


def check_geography(post_text, channel):
    """
    Проверка географии публикации.

    Общие каналы:
    город должен быть указан в тексте.

    Локальные каналы:
    допускается отсутствие города в тексте,
    если в названии канала есть Алматы или Астана.
    """

    text = normalize(post_text)
    channel = normalize(channel)

    # Сначала исключаем Россию
    for pattern in RUSSIA_REGEX:
        if pattern.search(text):
            return False, "Российская география"

    # Исключаем другие города Казахстана
    other_city = has_other_kz_city(text)

    if other_city:
        return False, f"Другой город Казахстана: {other_city}"

    # Проверяем целевые города
    found_cities = []

    for city, pattern in TARGET_CITIES.items():
        if pattern.search(text):
            found_cities.append(city)

    if found_cities:
        return True, " + ".join(found_cities)

    # Если канал сам является алматинским
    if "almaty" in channel or "алматы" in channel:
        return True, "Алматы (локальный канал)"

    # Если канал относится к Астане
    if "astana" in channel or "астана" in channel:
        return True, "Астана (локальный канал)"

    return False, "Город не определен"


def send_telegram(message):
    try:
        response = requests.post(
            TELEGRAM_API,
            data={
                "chat_id": GROUP_ID,
                "text": message,
                "disable_web_page_preview": True
            },
            timeout=30
        )

        data = response.json()

        if not data.get("ok"):
            print(
                "Ошибка Telegram:",
                data.get("description")
            )
            return False

        return True

    except Exception as error:
        print("Ошибка отправки Telegram:", error)
        return False


def main():

    print("================================")
    print("SMM LEAD KZ — ПОИСК ВАКАНСИЙ")
    print("География: Алматы и Астана")
    print("================================")

    new_count = 0
    rejected_geo = 0
    rejected_keywords = 0
    checked_count = 0

    for channel in channels:

        print(f"\nПроверяем @{channel}...")

        try:

            url = f"https://t.me/s/{channel}"

            response = session.get(
                url,
                timeout=30
            )

            response.raise_for_status()

            soup = BeautifulSoup(
                response.text,
                "html.parser"
            )

            messages = soup.select(
                ".tgme_widget_message[data-post]"
            )

            print(
                "Получено публикаций:",
                len(messages)
            )

            for message in messages:

                text_block = message.select_one(
                    ".tgme_widget_message_text"
                )

                if not text_block:
                    continue

                post_text = text_block.get_text(
                    " ",
                    strip=True
                )

                if not post_text:
                    continue

                checked_count += 1

                # Проверка ключевых слов
                normalized_text = normalize(post_text)

                found = [
                    word
                    for word in keywords
                    if word in normalized_text
                ]

                if not found:
                    rejected_keywords += 1
                    continue

                # Проверка географии
                geo_ok, geo_name = check_geography(
                    post_text,
                    channel
                )

                if not geo_ok:
                    rejected_geo += 1
                    continue

                # ID публикации
                post_id = message.get("data-post", "")

                if not post_id:
                    continue

                if post_id in sent:
                    continue

                post_link = f"https://t.me/{post_id}"

                print(
                    "Подходящая публикация:",
                    geo_name,
                    post_link
                )

                # Поиск телефона
                phones = find_phones(post_text)

                notification = (
                    "🎯 НОВЫЙ SMM-ЛИД KZ\n\n"
                    f"📍 География: {geo_name}\n"
                    f"📂 Источник: @{channel}\n"
                    f"🔎 Совпадения: {', '.join(found[:5])}\n\n"
                    f"📝 ОБЪЯВЛЕНИЕ:\n"
                    f"{post_text[:1000]}\n\n"
                    f"🔗 Открыть публикацию:\n"
                    f"{post_link}"
                )

                if phones:

                    phone = phones[0]

                    personal_message = make_message(
                        post_text
                    )

                    whatsapp_link = make_whatsapp_link(
                        phone,
                        personal_message
                    )

                    notification += (
                        "\n\n📱 НАЙДЕН КОНТАКТ\n"
                        f"Номер: +{phone}\n\n"
                        "💬 ГОТОВОЕ ПРЕДЛОЖЕНИЕ:\n"
                        f"{personal_message[:900]}\n\n"
                        "📲 ОТКРЫТЬ WHATSAPP:\n"
                        f"{whatsapp_link}"
                    )

                else:

                    notification += (
                        "\n\n📱 Номер телефона не найден."
                    )

                # Отправка в Telegram
                if send_telegram(notification):

                    sent.add(post_id)

                    new_count += 1

                    SENT_FILE.write_text(
                        json.dumps(
                            sorted(sent),
                            ensure_ascii=False,
                            indent=2
                        ),
                        encoding="utf-8"
                    )

                    print(
                        "УСПЕШНО ОТПРАВЛЕНО:",
                        post_link
                    )

                # Небольшая пауза
                time.sleep(0.5)

        except Exception as error:

            print(
                f"Ошибка при проверке @{channel}:",
                error
            )

        time.sleep(1)

    print("\n================================")
    print("ИТОГИ ПОИСКА")
    print("================================")

    print("Проверено публикаций:", checked_count)
    print("Отсеяно по ключевым словам:", rejected_keywords)
    print("Отсеяно по географии:", rejected_geo)
    print("Новых лидов отправлено:", new_count)
    print("Всего сохранено:", len(sent))

    print("================================")


if __name__ == "__main__":
    main()
