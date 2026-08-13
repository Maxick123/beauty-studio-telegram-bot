import logging
from datetime import date, datetime, timedelta, time
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext

from config import ADMIN_IDS
from database.engine import async_session
from database.requests import get_service, get_masters_for_service, get_master, get_master_schedule, get_appointments_for_master, create_appointment, get_user, update_user_phone, add_user, get_services_for_master, get_active_categories, get_available_dates, update_appointment_datetime
from utils.fsm_states import BookingState
from utils.date_utils import generate_time_slots, filter_available_slots
from keyboards.booking_kbs import booking_masters_kb, booking_dates_kb, booking_times_kb, phone_request_kb, booking_confirm_kb
from keyboards.user_kbs import main_menu_kb, BOOK, services_kb, categories_kb
from keyboards.admin_kbs import admin_appointment_kb

booking_router = Router()

async def generate_dates_keyboard(session, master_id: int, duration: int, appointment_id: int | None = None, page: int = 0):
    future_dates = await get_available_dates(
        session, master_id, duration, days=30, exclude_appointment_id=appointment_id
    )
    return booking_dates_kb(
        future_dates,
        is_rescheduling=appointment_id is not None,
        page=page,
    ), bool(future_dates)

async def show_date_picker(message, state: FSMContext, *, edit: bool = True, page: int = 0):
    data = await state.get_data()
    async with async_session() as session:
        keyboard, has_dates = await generate_dates_keyboard(
            session,
            data["master_id"],
            data["duration"],
            data.get("appointment_id") if data.get("is_rescheduling") else None,
            page,
        )
    if not has_dates:
        text = "У мастера пока нет свободных дат. Выберите другого мастера или попробуйте позже."
        if edit:
            await message.edit_text(text)
        else:
            await message.answer(text)
        return False
    prefix = "🔄 <b>Перенос записи</b>\n" if data.get("is_rescheduling") else ""
    text = f"{prefix}👩 Мастер: <b>{data['master_name']}</b>\n\nВыберите удобную дату:"
    if edit:
        await message.edit_text(text, reply_markup=keyboard)
    else:
        await message.answer(text, reply_markup=keyboard)
    return True

async def get_available_times(data: dict):
    selected_date = date.fromisoformat(data["date"])
    async with async_session() as session:
        schedule = await get_master_schedule(session, data["master_id"], selected_date)
        appointments = await get_appointments_for_master(session, data["master_id"], selected_date) if schedule else []
    if data.get("is_rescheduling"):
        appointments = [item for item in appointments if item.id != data.get("appointment_id")]
    if not schedule:
        return selected_date, []
    slots = filter_available_slots(
        generate_time_slots(schedule.start_time, schedule.end_time, data["duration"]),
        appointments,
        data["duration"],
    )
    return selected_date, slots

async def show_time_picker(message, state: FSMContext, page: int = 0):
    data = await state.get_data()
    selected_date, slots = await get_available_times(data)
    if not slots:
        await message.edit_text("На эту дату свободного времени больше нет. Выберите другую дату.")
        await state.set_state(BookingState.choosing_date)
        return False
    await message.edit_text(
        f"📅 <b>{selected_date:%d.%m.%Y}</b>\n\nВыберите удобное время:",
        reply_markup=booking_times_kb(slots, page=page),
    )
    return True

async def begin_service_selection(message: Message, master_id: int, state: FSMContext):
    async with async_session() as session:
        master = await get_master(session, master_id)
        services = await get_services_for_master(session, master_id)
    if not master or not master.is_active or not services:
        await message.answer("У этого мастера сейчас нет доступных услуг.", reply_markup=main_menu_kb())
        return
    await state.clear()
    await state.update_data(master_id=master.id, master_name=master.name)
    await state.set_state(BookingState.choosing_service)
    await message.answer(f"Мастер: <b>{master.name}</b>\nВыберите услугу:", reply_markup=services_kb(services, prefix="b_srv"))

@booking_router.message(F.text == BOOK)
async def start_booking(message: Message, state: FSMContext):
    await state.clear()
    async with async_session() as session:
        categories = await get_active_categories(session)
    await message.answer("Выберите категорию услуг:", reply_markup=categories_kb(categories))

@booking_router.callback_query(F.data.startswith("book_srv_"))
async def start_booking_from_service(callback: CallbackQuery, state: FSMContext):
    service_id = int(callback.data.removeprefix("book_srv_"))
    async with async_session() as session:
        service = await get_service(session, service_id)
        masters = await get_masters_for_service(session, service_id)
    if not service or not service.is_active or not masters:
        await callback.answer("Эта услуга сейчас недоступна.", show_alert=True)
        return
    await state.clear()
    await state.update_data(service_id=service.id, service_name=service.name, duration=service.duration, price=service.price)
    await state.set_state(BookingState.choosing_master)
    await callback.message.edit_text(f"Вы выбрали услугу <b>{service.name}</b>.\nВыберите мастера:", reply_markup=booking_masters_kb(masters))
    await callback.answer()

@booking_router.callback_query(F.data.startswith("book_master_"))
async def start_booking_from_master(callback: CallbackQuery, state: FSMContext):
    master_id = int(callback.data.removeprefix("book_master_"))
    if callback.message.photo:
        await callback.message.delete()
        await begin_service_selection(callback.message, master_id, state)
    else:
        await begin_service_selection(callback.message, master_id, state)
    await callback.answer()

@booking_router.callback_query(BookingState.choosing_service, F.data.startswith("b_srv_"))
async def select_service_for_master(callback: CallbackQuery, state: FSMContext):
    service_id = int(callback.data.removeprefix("b_srv_"))
    data = await state.get_data()
    async with async_session() as session:
        service = await get_service(session, service_id)
        compatible = await get_services_for_master(session, data["master_id"])
    if not service or service_id not in {item.id for item in compatible}:
        await callback.answer("Эта услуга недоступна у выбранного мастера.", show_alert=True)
        return
    await state.update_data(service_id=service.id, service_name=service.name, duration=service.duration, price=service.price)
    await state.set_state(BookingState.choosing_date)
    await show_date_picker(callback.message, state)
    await callback.answer()

@booking_router.callback_query(F.data == "cancel_booking")
async def cancel_booking(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    text = "Перенос отменён. Исходная запись сохранена." if data.get("is_rescheduling") else "Создание записи отменено."
    await callback.message.edit_text(text)
    await callback.message.answer("Главное меню", reply_markup=main_menu_kb())
    await callback.answer()

@booking_router.callback_query(BookingState.choosing_master, F.data.startswith("b_master_"))
async def process_master_selection(callback: CallbackQuery, state: FSMContext):
    master_id = int(callback.data.removeprefix("b_master_"))
    data = await state.get_data()
    async with async_session() as session:
        master = await get_master(session, master_id)
        compatible = await get_masters_for_service(session, data["service_id"])
    if not master or master_id not in {item.id for item in compatible}:
        await callback.answer("Этот мастер недоступен для услуги.", show_alert=True)
        return
    await state.update_data(master_id=master.id, master_name=master.name)
    await state.set_state(BookingState.choosing_date)
    await show_date_picker(callback.message, state)
    await callback.answer()

@booking_router.callback_query(BookingState.choosing_date, F.data.startswith("b_date_"))
async def process_date_selection(callback: CallbackQuery, state: FSMContext):
    try:
        selected_date = date.fromisoformat(callback.data.removeprefix("b_date_"))
    except ValueError:
        await callback.answer("Некорректная дата.", show_alert=True); return
    await state.update_data(date=selected_date.isoformat())
    await state.set_state(BookingState.choosing_time)
    await show_time_picker(callback.message, state)
    await callback.answer()

@booking_router.callback_query(BookingState.choosing_date, F.data.startswith("b_dates_page_"))
async def paginate_dates(callback: CallbackQuery, state: FSMContext):
    page = int(callback.data.removeprefix("b_dates_page_"))
    await show_date_picker(callback.message, state, page=page)
    await callback.answer()

@booking_router.callback_query(BookingState.choosing_date, F.data == "b_dates_counter")
async def dates_counter(callback: CallbackQuery):
    await callback.answer("Используйте стрелки для просмотра других дат.")

@booking_router.callback_query(BookingState.choosing_time, F.data.startswith("b_times_page_"))
async def paginate_times(callback: CallbackQuery, state: FSMContext):
    page = int(callback.data.removeprefix("b_times_page_"))
    await show_time_picker(callback.message, state, page=page)
    await callback.answer()

@booking_router.callback_query(BookingState.choosing_time, F.data == "b_times_counter")
async def times_counter(callback: CallbackQuery):
    await callback.answer("Используйте стрелки для просмотра другого времени.")

@booking_router.callback_query(BookingState.choosing_time, F.data.startswith("b_time_"))
async def process_time_selection(callback: CallbackQuery, state: FSMContext):
    await state.update_data(time=callback.data.removeprefix("b_time_"))
    async with async_session() as session:
        user = await get_user(session, callback.from_user.id)
    if user and user.phone:
        await state.update_data(phone=user.phone)
        await show_confirmation(callback.message, state, edit=True)
    else:
        await state.set_state(BookingState.entering_phone)
        await callback.message.delete()
        await callback.message.answer("Для записи отправьте номер телефона.", reply_markup=phone_request_kb())
    await callback.answer()

@booking_router.message(BookingState.entering_phone, F.contact | F.text)
async def process_phone(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear(); await message.answer("Запись отменена.", reply_markup=main_menu_kb()); return
    phone = message.contact.phone_number if message.contact else (message.text or "").strip()
    if len(phone) < 5:
        await message.answer("Введите корректный номер или отправьте контакт."); return
    async with async_session() as session:
        user = await update_user_phone(session, message.from_user.id, phone)
        if not user:
            await add_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name, phone)
    await state.update_data(phone=phone)
    await show_confirmation(message, state)

async def show_confirmation(message: Message, state: FSMContext, edit: bool = False):
    data = await state.get_data()
    text = (f"<b>Проверьте запись:</b>\n\n💅 Услуга: {data['service_name']}\n👩 Мастер: {data['master_name']}\n"
            f"📅 Дата: {date.fromisoformat(data['date']).strftime('%d.%m.%Y')}\n🕙 Время: {data['time']}\n"
            f"💰 Стоимость: {data['price']} ₽\n📞 Телефон: {data['phone']}")
    await state.set_state(BookingState.confirming_booking)
    if edit:
        await message.edit_text(text, reply_markup=booking_confirm_kb(data.get("is_rescheduling", False)))
    else:
        await message.answer(text, reply_markup=booking_confirm_kb(data.get("is_rescheduling", False)))

@booking_router.callback_query(BookingState.choosing_date, F.data == "b_back_master")
async def back_to_master(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    async with async_session() as session:
        masters = await get_masters_for_service(session, data["service_id"])
    await state.set_state(BookingState.choosing_master)
    await callback.message.edit_text("Выберите мастера:", reply_markup=booking_masters_kb(masters))
    await callback.answer()

@booking_router.callback_query(BookingState.choosing_time, F.data == "b_back_date")
async def back_to_date(callback: CallbackQuery, state: FSMContext):
    await state.set_state(BookingState.choosing_date)
    await show_date_picker(callback.message, state)
    await callback.answer()

@booking_router.callback_query(BookingState.confirming_booking, F.data == "b_confirm")
async def confirm_booking(callback: CallbackQuery, state: FSMContext, bot: Bot):
    data = await state.get_data()
    selected_date = date.fromisoformat(data["date"])
    start_time = time.fromisoformat(data["time"])
    end_time = (datetime.combine(selected_date, start_time) + timedelta(minutes=data["duration"])).time()
    async with async_session() as session:
        schedule = await get_master_schedule(session, data["master_id"], selected_date)
        appointments = await get_appointments_for_master(session, data["master_id"], selected_date)
        if data.get("is_rescheduling"):
            appointments = [a for a in appointments if a.id != data.get("appointment_id")]
        free_slots = filter_available_slots(generate_time_slots(schedule.start_time, schedule.end_time, data["duration"]), appointments, data["duration"]) if schedule else []
        if start_time not in free_slots:
            await callback.answer("Это время уже заняли. Выберите другое.", show_alert=True); return
            
        if data.get("is_rescheduling"):
            appointment = await update_appointment_datetime(session, data["appointment_id"], selected_date, start_time, end_time)
            msg_text = "✅ Ваша запись успешно перенесена! Ждём вас в Beauty Studio."
        else:
            user = await get_user(session, callback.from_user.id) or await add_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name, data.get("phone"))
            appointment = await create_appointment(session, user.id, data["master_id"], data["service_id"], selected_date, start_time, end_time, data["price"])
            msg_text = "✅ Ваша запись успешно создана! Ждём вас в Beauty Studio."

    action = "перенёс запись" if data.get("is_rescheduling") else "создал новую запись"
    admin_text = (
        f"🔔 <b>Клиент {action}</b>\n\n"
        f"👤 {callback.from_user.full_name or callback.from_user.username or 'Без имени'}\n"
        f"📞 {data.get('phone') or 'Телефон не указан'}\n"
        f"💅 {data['service_name']}\n👩 {data['master_name']}\n"
        f"📅 {selected_date:%d.%m.%Y} в {start_time:%H:%M}\n"
        f"💰 {data['price']} ₽\n🆔 Запись #{appointment.id}\n\n"
        f"Статус: ⏳ ожидает подтверждения"
    )
    delivered = 0
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                admin_id,
                admin_text,
                reply_markup=admin_appointment_kb(
                    appointment.id,
                    client_telegram_id=callback.from_user.id,
                ),
            )
            delivered += 1
        except Exception:
            logging.exception("Не удалось отправить уведомление администратору %s", admin_id)
    if not delivered:
        logging.error("Уведомление о записи #%s не доставлено ни одному администратору", appointment.id)
    await state.clear()
    await callback.message.edit_text(msg_text)
    await callback.message.answer("Главное меню", reply_markup=main_menu_kb())
    await callback.answer()
