import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

from config import BOT_TOKEN
from database.engine import init_db
from services.demo_data import insert_demo_data
from handlers.user_handlers import user_router
from handlers.booking_fsm import booking_router
from handlers.profile_handlers import profile_router
from handlers.admin_handlers import admin_router
from handlers.support_handlers import support_router
from services.scheduler import setup_scheduler

logging.basicConfig(level=logging.INFO)

async def main():
    # 1. Init Database and Demo Data
    await init_db()
    await insert_demo_data()

    # 2. Setup Bot
    if not BOT_TOKEN:
        logging.error("BOT_TOKEN is not set in .env")
        return

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()

    dp.include_router(support_router)
    dp.include_router(user_router)
    dp.include_router(booking_router)
    dp.include_router(profile_router)
    dp.include_router(admin_router)
    
    setup_scheduler(bot)
    
    logging.info("Starting bot...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
