import os
from dotenv import load_dotenv

load_dotenv()

API_TOKEN = os.getenv("BOT_TOKEN")
DB_FILENAME = "quiz_bot.db"

if not API_TOKEN:
    raise RuntimeError("BOT_TOKEN не найден. Проверь файл .env")
