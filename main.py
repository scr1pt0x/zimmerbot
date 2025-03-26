import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message

from handlers.client import client_router
from handlers.installer import installer_router
from handlers.admin import admin_router
from handlers.lender import lender_router
from auto_notify import reminder_loop
import db
from config import BOT_TOKEN

logging.basicConfig(level=logging.INFO)

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)

storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Подключение всех роутеров
dp.include_routers(
    client_router,
    installer_router,
    admin_router,
    lender_router
)

async def main():
    await db.init_db()
    asyncio.create_task(reminder_loop(bot))
    print("Bot is running and DB connected.")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())

if __name__ == "__main__":
    asyncio.run(main())