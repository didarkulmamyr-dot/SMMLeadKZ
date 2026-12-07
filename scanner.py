
import os
import json
import requests
from pathlib import Path
from dotenv import load_dotenv
from bs4 import BeautifulSoup
from whatsapp import find_phones, make_message, make_whatsapp_link

BASE = Path(__file__).parent

load_dotenv(BASE / ".env")

TOKEN = os.getenv("BOT_TOKEN")
GROUP_ID = os.getenv("GROUP_ID")

if not TOKEN or not GROUP_ID:
    print("Ошибка: отсутствует BOT_TOKEN или GROUP_ID")
    raise SystemExit(1)

keywords = [
    x.strip().lower()
    for x in (BASE / "keywords.txt").read_text(encoding="utf-8").splitlines()
    if x.strip()
]

channels = [
    x.strip().replace("@", "")
    for x in (BASE / "channels.txt").read_text(encoding="utf-8").splitlines()
    if x.strip()
]

sent_file = BASE / "sent_posts.json"
sent = json.loads(sent_file.read_text(encoding="utf-8")) if sent_file.exists() else []

session = requests.Session()
session.headers.update({"User-Agent": "Mozilla/5.0"})

new_count = 0

for channel in channels:
    print(f"\nПроверяем @{channel}...")

    try:
        url = "https:" + "/" + "/t.me/s/" + channel
        response = session.get(url, timeout=20)

        if response.status_code != 200:
            print("Канал недоступен")
            continue

        soup = BeautifulSoup(response.text, "html.parser")

        for message in soup.select(".tgme_widget_message"):
            text_block = message.select_one(".tgme_widget_message_text")

            if not text_block:
                continue

            post_text = text_block.get_text(" ", strip=True)
            found = [word for word in keywords if word in post_text.lower()]

            if not found:
                continue

            post_id = message.get("data-post", "")

            if not post_id or post_id in sent:
                continue

            post_link = "https:" + "/" + "/t.me/" + post_id

            notification = (
                "🔎 НОВОЕ SMM-ОБЪЯВЛЕНИЕ\n\n"
                f"📂 Источник: @{channel}\n"
                f"🔑 Совпадения: {', '.join(found[:5])}\n\n"
                f"📝 {post_text[:2200]}\n\n"
                f"🔗 Открыть объявление:\n{post_link}"
            )

            phones = find_phones(post_text)

            if phones:
                phone = phones[0]
                personal_message = make_message(post_text)
                whatsapp_link = make_whatsapp_link(phone, personal_message)

                notification += (
                    "\n\n📱 НАЙДЕН КОНТАКТ WHATSAPP\n"
                    f"Номер: +{phone}\n\n"
                    "✉️ ПОДГОТОВЛЕННОЕ СООБЩЕНИЕ:\n"
                    f"{personal_message}\n\n"
                    "💬 ОТКРЫТЬ WHATSAPP:\n"
                    f"{whatsapp_link}"
                )
            else:
                notification += "\n\n📱 Номер WhatsApp в объявлении не найден."

            api_url = "https:" + "/" + "/api.telegram.org/bot" + TOKEN + "/sendMessage"

            result = requests.post(
                api_url,
                data={
                    "chat_id": GROUP_ID,
                    "text": notification,
                    "disable_web_page_preview": True
                },
                timeout=20
            )

            data = result.json()

            if data.get("ok"):
                sent.append(post_id)
                new_count += 1

                sent_file.write_text(
                    json.dumps(sent, ensure_ascii=False, indent=2),
                    encoding="utf-8"
                )

                print(f"Отправлено: {post_link}")
            else:
                print("Telegram не принял сообщение:", data.get("description"))

    except Exception as error:
        print(f"Ошибка при проверке @{channel}: {error}")

print("\n==============================")
print("Новых объявлений отправлено:", new_count)
print("Всего сохранено объявлений:", len(sent))
print("==============================")
