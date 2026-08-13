from datetime import datetime, date, time
from typing import List, Optional
from sqlalchemy import String, Integer, ForeignKey, Boolean, Date, Time, DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.ext.asyncio import AsyncAttrs

class Base(AsyncAttrs, DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(unique=True, index=True)
    username: Mapped[Optional[str]]
    full_name: Mapped[Optional[str]]
    phone: Mapped[Optional[str]]
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    appointments: Mapped[List["Appointment"]] = relationship(back_populates="user")
    waiting_list: Mapped[List["WaitingList"]] = relationship(back_populates="user")

class Master(Base):
    __tablename__ = "masters"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    description: Mapped[Optional[str]]
    photo_id: Mapped[Optional[str]]
    is_active: Mapped[bool] = mapped_column(default=True)
    
    # Relationships
    services: Mapped[List["Service"]] = relationship(secondary="master_services", back_populates="masters", lazy="selectin")
    schedules: Mapped[List["Schedule"]] = relationship(back_populates="master", cascade="all, delete-orphan")
    appointments: Mapped[List["Appointment"]] = relationship(back_populates="master")

class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    category: Mapped[str]
    description: Mapped[Optional[str]]
    price: Mapped[int]
    duration: Mapped[int] # in minutes
    is_active: Mapped[bool] = mapped_column(default=True)

    masters: Mapped[List["Master"]] = relationship(secondary="master_services", back_populates="services")
    appointments: Mapped[List["Appointment"]] = relationship(back_populates="service")
    waiting_list: Mapped[List["WaitingList"]] = relationship(back_populates="service")

class MasterService(Base):
    __tablename__ = "master_services"

    master_id: Mapped[int] = mapped_column(ForeignKey("masters.id", ondelete="CASCADE"), primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="CASCADE"), primary_key=True)

class Schedule(Base):
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    master_id: Mapped[int] = mapped_column(ForeignKey("masters.id", ondelete="CASCADE"))
    date: Mapped[date] # Date of work
    start_time: Mapped[time]
    end_time: Mapped[time]
    is_working_day: Mapped[bool] = mapped_column(default=True)

    master: Mapped["Master"] = relationship(back_populates="schedules")

class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    master_id: Mapped[int] = mapped_column(ForeignKey("masters.id"))
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    date: Mapped[date]
    start_time: Mapped[time]
    end_time: Mapped[time]
    status: Mapped[str] = mapped_column(default="pending") # pending, confirmed, cancelled, completed
    price: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="appointments")
    master: Mapped["Master"] = relationship(back_populates="appointments")
    service: Mapped["Service"] = relationship(back_populates="appointments")
    reminders: Mapped[List["Reminder"]] = relationship(back_populates="appointment", cascade="all, delete-orphan")

class Reminder(Base):
    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int] = mapped_column(ForeignKey("appointments.id", ondelete="CASCADE"))
    type: Mapped[str] # 24h, 2h
    is_sent: Mapped[bool] = mapped_column(default=False)
    scheduled_time: Mapped[datetime]

    appointment: Mapped["Appointment"] = relationship(back_populates="reminders")

class WaitingList(Base):
    __tablename__ = "waiting_list"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    date: Mapped[date]
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="waiting_list")
    service: Mapped["Service"] = relationship(back_populates="waiting_list")
