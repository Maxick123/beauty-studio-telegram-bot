import asyncio
from datetime import date, timedelta, time
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text, select

from database.engine import async_session, engine
from database.models import Base, Master, Service, MasterService, Schedule

async def ensure_future_schedules(session, days: int = 30):
    """Keep a rolling window in which every active master can be booked."""
    masters = list((await session.execute(select(Master).where(Master.is_active.is_(True)))).scalars())
    if not masters:
        return
    today = date.today()
    end_date = today + timedelta(days=days - 1)
    existing = set((await session.execute(
        select(Schedule.master_id, Schedule.date).where(
            Schedule.date >= today, Schedule.date <= end_date
        )
    )).all())
    for master in masters:
        for offset in range(days):
            work_date = today + timedelta(days=offset)
            if (master.id, work_date) not in existing:
                session.add(Schedule(
                    master_id=master.id,
                    date=work_date,
                    start_time=time(10, 0),
                    end_time=time(21, 0),
                    is_working_day=True,
                ))
    await session.commit()

async def drop_all_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    print("All tables dropped.")

async def insert_demo_data():
    async with async_session() as session:
        # Check if data already exists
        check = await session.execute(text("SELECT COUNT(id) FROM masters"))
        if check.scalar() > 0:
            await ensure_future_schedules(session)
            print("Demo data already exists.")
            return

        print("Inserting demo data...")
        
        # 1. Services
        services_data = [
            Service(name="Маникюр", category="💅 Ногти", description="Аппаратный маникюр без покрытия", price=1500, duration=60),
            Service(name="Маникюр + покрытие", category="💅 Ногти", description="Снятие, аппаратный маникюр, покрытие гель-лак", price=2500, duration=90),
            Service(name="Наращивание ногтей", category="💅 Ногти", description="Наращивание на формах, гель-лак", price=3500, duration=150),
            Service(name="Педикюр", category="💅 Ногти", description="Смарт-педикюр с покрытием", price=2800, duration=90),
            Service(name="Коррекция бровей", category="👁 Брови и ресницы", description="Коррекция и окрашивание краской/хной", price=1200, duration=45),
            Service(name="Ламинирование ресниц", category="👁 Брови и ресницы", description="Ламинирование, окрашивание, ботокс", price=2500, duration=75),
            Service(name="Стрижка", category="💇 Волосы", description="Женская стрижка с укладкой", price=2000, duration=60),
            Service(name="Окрашивание", category="💇 Волосы", description="Сложное окрашивание (airtouch, балаяж)", price=6000, duration=240)
        ]
        session.add_all(services_data)
        await session.commit()
        
        # 2. Masters
        anna = Master(name="Анна", description="Топ-мастер ногтевого сервиса. Опыт работы 5 лет.", photo_id="media/anna.jpg")
        maria = Master(name="Мария", description="Мастер ногтевого сервиса. Идеальный френч.", photo_id="media/maria.jpg")
        ekaterina = Master(name="Екатерина", description="Бровист-ламимейкер. Делает идеальный взгляд.", photo_id="media/ekaterina.jpg")
        
        session.add_all([anna, maria, ekaterina])
        await session.commit()

        # 3. Master - Services
        anna_services = [1, 2, 3] # Маникюр, покрытие, наращивание
        maria_services = [1, 2, 4] # Маникюр, покрытие, педикюр
        ekaterina_services = [5, 6] # Брови, ресницы

        for s_id in anna_services:
            session.add(MasterService(master_id=anna.id, service_id=s_id))
        for s_id in maria_services:
            session.add(MasterService(master_id=maria.id, service_id=s_id))
        for s_id in ekaterina_services:
            session.add(MasterService(master_id=ekaterina.id, service_id=s_id))
        
        await session.commit()

        # 4. Schedule (for next 14 days)
        today = date.today()
        schedules = []
        for i in range(14):
            current_date = today + timedelta(days=i)
            # Anna works 2/2
            if i % 4 < 2:
                schedules.append(Schedule(master_id=anna.id, date=current_date, start_time=time(10, 0), end_time=time(20, 0)))
            # Maria works MWF
            if current_date.weekday() in [0, 2, 4]:
                schedules.append(Schedule(master_id=maria.id, date=current_date, start_time=time(9, 0), end_time=time(18, 0)))
            # Ekaterina works every day
            schedules.append(Schedule(master_id=ekaterina.id, date=current_date, start_time=time(12, 0), end_time=time(21, 0)))

        session.add_all(schedules)
        await session.commit()
        await ensure_future_schedules(session)
        
        print("Demo data inserted successfully.")

if __name__ == "__main__":
    asyncio.run(insert_demo_data())
