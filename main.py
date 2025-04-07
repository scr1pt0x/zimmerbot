import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage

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
    try:
        await db.init_db()
        logging.info("✅ DB подключена")
        asyncio.create_task(reminder_loop(bot))
        logging.info("🔁 Запущен цикл напоминаний и контроля доступа")
        logging.info("🤖 ZimmerBot запущен и готов к работе")
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    except Exception as e:
        logging.exception("❌ Ошибка при запуске бота:", exc_info=e)

if __name__ == "__main__":
    asyncio.run(main())