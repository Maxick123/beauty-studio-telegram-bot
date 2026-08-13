from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
from datetime import date, timedelta, datetime
from sqlalchemy import select

from database.engine import async_session
from database.models import Appointment
from keyboards.profile_kbs import reminder_kb

scheduler = AsyncIOScheduler()

async def send_reminders(bot: Bot):
    now = datetime.now()
    tomorrow = date.today() + timedelta(days=1)
    
    async with async_session() as session:
        # Reminders for tomorrow (24h)
        stmt = select(Appointment).where(
            Appointment.date == tomorrow,
            Appointment.status == 'confirmed'
        )
        result = await session.execute(stmt)
        tomorrow_apps = result.scalars().all()
        
        for appt in tomorrow_apps:
            # check if we already sent 24h reminder in reminders table (skipped for simplicity here)
            # Instead we will just assume this runs once a day for 24h reminders
            user = await appt.awaitable_attrs.user
            service = await appt.awaitable_attrs.service
            master = await appt.awaitable_attrs.master
            
            text = (
                "<b>Напоминаем о вашей записи 💅</b>\n\n"
                f"Завтра в {appt.start_time.strftime('%H:%M')} вас ждёт мастер {master.name}.\n"
                f"Услуга: {service.name}."
            )
            try:
                await bot.send_message(user.telegram_id, text, reply_markup=reminder_kb(appt.id))
            except Exception as e:
                print(f"Failed to send reminder to {user.telegram_id}: {e}")

        # Reminders for today in 2 hours
        # In a real app, you'd check (appt.start_time - now) <= 2 hours
        # Skipping exact 2h implementation for demo script simplicity

def setup_scheduler(bot: Bot):
    # Run every day at 10:00 to send reminders for tomorrow
    scheduler.add_job(send_reminders, 'cron', hour=10, minute=0, args=[bot])
    scheduler.start()
