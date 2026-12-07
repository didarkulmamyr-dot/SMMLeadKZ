import os
import json
import requests
from pathlib import Path
from dotenv import load_dotenv
from bs4 import BeautifulSoup

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

TOKEN = os.getenv("BOT_TOKEN")
GROUP_ID = os.getenv("GROUP_ID")

if not TOKEN or not GROUP_ID:
    print("Ошибка: проверь наличие BOT_TOKEN и GROUP_ID в .env")
    raise SystemExit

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

if sent_file.exists():
    sent = json.loads(sent_file.read_text(encoding="utf-8"))
else:
    sent = []

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0"
})

new_count = 0

for channel in channels:
    print(f"\nПроверяем @{channel}...")

    try:
        url = f"https://t.me/s/{channel}"
        response = session.get(url, timeout=20)

        if response.status_code != 200:
            print("Канал недоступен")
            continue

        soup = BeautifulSoup(response.text, "html.parser")
        messages = soup.select(".tgme_widget_message")

        for message in messages:
            text_block = message.select_one(".tgme_widget_message_text")

            if not text_block:
                continue

            post_text = text_block.get_text(" ", strip=True)
            found = [word for word in keywords if word in post_text.lower()]

            if not found:
                continue

            post_id = message.get("data-post", "")

            if not post_id:
                continue

            if post_id in sent:
                continue

            post_link = f"https://t.me/{post_id}"

            notification = (
                "🔎 НОВОЕ SMM-ОБЪЯВЛЕНИЕ\n\n"
                f"📂 Источник: @{channel}\n"
                f"🔑 Совпадения: {', '.join(found[:5])}\n\n"
                f"📝 {post_text[:2800]}\n\n"
                f"🔗 Открыть объявление:\n{post_link}"
            )

            api_url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

            result = requests.post(
                api_url,
                data={
                    "chat_id": GROUP_ID,
                    "text": notification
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
