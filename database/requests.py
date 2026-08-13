from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from datetime import date, time, timedelta

from database.models import User, Master, Service, Schedule, Appointment

async def add_user(session: AsyncSession, telegram_id: int, username: Optional[str], full_name: Optional[str], phone: Optional[str] = None):
    stmt = select(User).where(User.telegram_id == telegram_id)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()
    
    if not user:
        user = User(telegram_id=telegram_id, username=username, full_name=full_name, phone=phone)
        session.add(user)
        await session.commit()
    return user

async def get_user(session: AsyncSession, telegram_id: int):
    stmt = select(User).where(User.telegram_id == telegram_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

async def update_user_phone(session: AsyncSession, telegram_id: int, phone: str):
    user = await get_user(session, telegram_id)
    if user:
        user.phone = phone
        await session.commit()
    return user

async def get_active_categories(session: AsyncSession) -> List[str]:
    stmt = select(Service.category).where(Service.is_active == True).distinct()
    result = await session.execute(stmt)
    return list(result.scalars().all())

async def get_services_by_category(session: AsyncSession, category: str) -> List[Service]:
    stmt = select(Service).where(Service.category == category, Service.is_active == True)
    result = await session.execute(stmt)
    return list(result.scalars().all())

async def get_services_for_master(session: AsyncSession, master_id: int) -> List[Service]:
    stmt = select(Service).where(
        Service.masters.any(Master.id == master_id), Service.is_active.is_(True)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())

async def get_service(session: AsyncSession, service_id: int) -> Service:
    stmt = select(Service).where(Service.id == service_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

async def get_masters_for_service(session: AsyncSession, service_id: int) -> List[Master]:
    stmt = select(Master).where(Master.services.any(Service.id == service_id), Master.is_active == True)
    result = await session.execute(stmt)
    return list(result.scalars().all())

async def get_all_masters(session: AsyncSession) -> List[Master]:
    stmt = select(Master).where(Master.is_active == True)
    result = await session.execute(stmt)
    return list(result.scalars().all())

async def get_master(session: AsyncSession, master_id: int) -> Master:
    stmt = select(Master).where(Master.id == master_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

async def get_master_schedule(session: AsyncSession, master_id: int, date_val: date) -> Schedule:
    stmt = select(Schedule).where(Schedule.master_id == master_id, Schedule.date == date_val, Schedule.is_working_day == True)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

async def get_appointments_for_master(session: AsyncSession, master_id: int, date_val: date) -> List[Appointment]:
    stmt = select(Appointment).where(
        Appointment.master_id == master_id, 
        Appointment.date == date_val,
        Appointment.status.in_(['pending', 'confirmed'])
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())

async def create_appointment(session: AsyncSession, user_id: int, master_id: int, service_id: int, date_val: date, start_time: time, end_time: time, price: int):
    appointment = Appointment(
        user_id=user_id,
        master_id=master_id,
        service_id=service_id,
        date=date_val,
        start_time=start_time,
        end_time=end_time,
        price=price
    )
    session.add(appointment)
    await session.commit()
    return appointment

async def get_user_appointments(session: AsyncSession, user_id: int) -> List[Appointment]:
    stmt = select(Appointment).where(
        Appointment.user_id == user_id,
        Appointment.status.in_(['pending', 'confirmed'])
    ).order_by(Appointment.date, Appointment.start_time)
    result = await session.execute(stmt)
    return list(result.scalars().all())

async def cancel_appointment(session: AsyncSession, appointment_id: int):
    stmt = select(Appointment).where(Appointment.id == appointment_id)
    result = await session.execute(stmt)
    appointment = result.scalar_one_or_none()
    if appointment and appointment.status in ('pending', 'confirmed'):
        appointment.status = 'cancelled'
        await session.commit()
        return True
    return False

async def get_appointment(session: AsyncSession, appointment_id: int) -> Appointment:
    stmt = select(Appointment).where(Appointment.id == appointment_id)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

async def get_master_future_schedules(session: AsyncSession, master_id: int, days: int = 14) -> List[date]:
    today = date.today()
    end_date = today + timedelta(days=days)
    stmt = select(Schedule.date).where(
        Schedule.master_id == master_id,
        Schedule.is_working_day == True,
        Schedule.date >= today,
        Schedule.date <= end_date
    ).order_by(Schedule.date)
    result = await session.execute(stmt)
    return list(result.scalars().all())

async def get_available_dates(
    session: AsyncSession,
    master_id: int,
    duration: int,
    days: int = 30,
    exclude_appointment_id: Optional[int] = None,
) -> List[date]:
    from utils.date_utils import generate_time_slots, filter_available_slots
    dates = await get_master_future_schedules(session, master_id, days)
    available = []
    for value in dates:
        schedule = await get_master_schedule(session, master_id, value)
        appointments = await get_appointments_for_master(session, master_id, value)
        if exclude_appointment_id:
            appointments = [item for item in appointments if item.id != exclude_appointment_id]
        slots = filter_available_slots(
            generate_time_slots(schedule.start_time, schedule.end_time, duration),
            appointments,
            duration,
        )
        if slots:
            available.append(value)
    return available

async def update_appointment_datetime(session: AsyncSession, appointment_id: int, date_val: date, start_time: time, end_time: time):
    appt = await get_appointment(session, appointment_id)
    if appt:
        appt.date = date_val
        appt.start_time = start_time
        appt.end_time = end_time
        appt.status = 'pending'
        await session.commit()
        return appt
    return False

async def get_user_appointment(session: AsyncSession, appointment_id: int, telegram_id: int) -> Appointment:
    stmt = (
        select(Appointment)
        .join(User)
        .where(Appointment.id == appointment_id, User.telegram_id == telegram_id)
        .options(selectinload(Appointment.service), selectinload(Appointment.master))
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()
