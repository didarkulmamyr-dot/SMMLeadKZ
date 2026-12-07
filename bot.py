import os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")
GROUP_ID = os.getenv("GROUP_ID")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("SMM Lead KZ работает!")

async def get_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"ID этой группы: {update.effective_chat.id}"
    )

async def test(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not GROUP_ID:
        await update.message.reply_text("Не указан GROUP_ID в .env")
        return

    await context.bot.send_message(
        chat_id=int(GROUP_ID),
        text="Тестовое уведомление: SMM Lead KZ готов отправлять новые лиды!"
    )
    await update.message.reply_text("Тест отправлен в группу!")

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("id", get_id))
    app.add_handler(CommandHandler("test", test))

    print("SMM Lead KZ запущен!")
    app.run_polling()

if __name__ == "__main__":
    main()
