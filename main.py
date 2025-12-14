import asyncio
import logging

from aiogram import Bot, Dispatcher

from config import API_TOKEN
from db import ensure_schema_and_migrate
from handlers import register_handlers
from quiz_engine import build_order

logging.basicConfig(level=logging.INFO)


async def main():
    bot = Bot(token=API_TOKEN)
    dp = Dispatcher()

    register_handlers(dp)

    # Миграция БД (нужно перед polling)
    await ensure_schema_and_migrate(build_order_func=build_order)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
