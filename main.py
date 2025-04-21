import asyncio
import logging
import os
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage
from aiohttp import web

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


async def handle_webhook(request):
    data = await request.json()
    logging.info(f"Webhook data received: {data}")

    if data.get("Status") == "CONFIRMED" and data.get("OrderId", "").startswith("access_"):
        telegram_id = int(data["OrderId"].split("_")[1])
        inst = await db.get_installer_by_telegram(telegram_id)
        if inst:
            logging.info(f"✅ Webhook: продлеваем доступ для {telegram_id}")
            await db.extend_installer_access(inst['id'])
            try:
                await bot.send_message(telegram_id, "✅ Оплата прошла успешно. Доступ продлён на 6 месяцев.")
            except Exception as e:
                logging.warning(f"Не удалось отправить сообщение: {e}")
    return web.Response(text="OK")


async def main():
    try:
        await db.init_db()
        logging.info("✅ DB подключена")
        asyncio.create_task(reminder_loop(bot))
        logging.info("🔁 Запущен цикл напоминаний и контроля доступа")

        app = web.Application()
        app.router.add_post("/tinkoff-webhook", handle_webhook)

        if os.getenv("ROLE") == "bot":
            asyncio.create_task(dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types()))

        runner = web.AppRunner(app)
        await runner.setup()
        port = int(os.getenv("PORT", 8080))
        site = web.TCPSite(runner, "0.0.0.0", port)
        await site.start()

        logging.info("🌐 Webhook приёмник запущен на /tinkoff-webhook")

        while True:
            await asyncio.sleep(3600)

    except Exception as e:
        logging.exception("❌ Ошибка при запуске бота:", exc_info=e)


if __name__ == "__main__":
    asyncio.run(main())