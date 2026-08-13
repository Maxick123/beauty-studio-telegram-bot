from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from config import ADMIN_IDS
from database.engine import async_session
from database.requests import get_user, get_user_appointments, cancel_appointment, get_user_appointment
from keyboards.profile_kbs import appointment_kb, confirm_cancel_kb
from keyboards.user_kbs import MY_APPOINTMENTS
from utils.fsm_states import BookingState

profile_router = Router()

STATUS_TEXT = {"pending": "⏳ Ожидает подтверждения", "confirmed": "✅ Подтверждена"}

async def load_user_appointments(telegram_id: int):
    async with async_session() as session:
        user = await get_user(session, telegram_id)
        appointments = await get_user_appointments(session, user.id) if user else []
        for appointment in appointments:
            await appointment.awaitable_attrs.service
            await appointment.awaitable_attrs.master
    return appointments

def user_appointment_text(appointment) -> str:
    return (
        f"📅 <b>{appointment.date:%d.%m.%Y} в {appointment.start_time:%H:%M}</b>\n"
        f"💅 {appointment.service.name}\n"
        f"👩 Мастер: {appointment.master.name}\n"
        f"💰 {appointment.price} ₽\n"
        f"{STATUS_TEXT.get(appointment.status, appointment.status)}"
    )

async def render_user_appointment(message, telegram_id: int, index: int, edit: bool = False):
    appointments = await load_user_appointments(telegram_id)
    if not appointments:
        if edit:
            await message.edit_text("У вас нет предстоящих записей.")
        else:
            await message.answer("У вас нет предстоящих записей.")
        return
    index = max(0, min(index, len(appointments) - 1))
    appointment = appointments[index]
    markup = appointment_kb(appointment.id, index, len(appointments))
    if edit:
        await message.edit_text(user_appointment_text(appointment), reply_markup=markup)
    else:
        await message.answer(user_appointment_text(appointment), reply_markup=markup)

@profile_router.message(F.text == MY_APPOINTMENTS)
async def show_my_appointments(message: Message):
    await render_user_appointment(message, message.from_user.id, 0)

@profile_router.callback_query(F.data.startswith("myapp_page_"))
async def paginate_my_appointments(callback: CallbackQuery):
    index = int(callback.data.removeprefix("myapp_page_"))
    await render_user_appointment(callback.message, callback.from_user.id, index, edit=True)
    await callback.answer()

@profile_router.callback_query(F.data == "myapp_counter")
async def my_appointments_counter(callback: CallbackQuery):
    await callback.answer("Используйте стрелки для переключения записей.")

@profile_router.callback_query(F.data.startswith("cancelapp_"))
async def prompt_cancel_app(callback: CallbackQuery):
    app_id = int(callback.data.removeprefix("cancelapp_"))
    async with async_session() as session:
        appointment = await get_user_appointment(session, app_id, callback.from_user.id)
    if not appointment or appointment.status not in ("pending", "confirmed"):
        await callback.answer("Запись не найдена или уже отменена.", show_alert=True)
        return
    await callback.message.edit_text("Вы уверены, что хотите отменить эту запись?", reply_markup=confirm_cancel_kb(app_id))
    await callback.answer()

@profile_router.callback_query(F.data == "keep_app")
async def keep_app(callback: CallbackQuery):
    await callback.message.delete()
    await callback.answer("Запись сохранена.")

@profile_router.callback_query(F.data.startswith("confirm_cancel_"))
async def do_cancel_app(callback: CallbackQuery, bot: Bot):
    app_id = int(callback.data.removeprefix("confirm_cancel_"))
    async with async_session() as session:
        appointment = await get_user_appointment(session, app_id, callback.from_user.id)
        if appointment:
            service_name = appointment.service.name
            date_text = f"{appointment.date:%d.%m.%Y} в {appointment.start_time:%H:%M}"
        success = await cancel_appointment(session, app_id) if appointment else False
    if success:
        await callback.message.edit_text("✅ Запись отменена.")
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_message(admin_id, f"ℹ️ Клиент отменил запись #{app_id}\n💅 {service_name}\n📅 {date_text}")
            except Exception:
                pass
    else:
        await callback.message.edit_text("Запись уже отменена или не найдена.")
    await callback.answer()

@profile_router.callback_query(F.data.startswith("reschedule_"))
async def start_reschedule(callback: CallbackQuery, state: FSMContext):
    app_id = int(callback.data.removeprefix("reschedule_"))
    async with async_session() as session:
        appointment = await get_user_appointment(session, app_id, callback.from_user.id)
        if not appointment or appointment.status not in ("pending", "confirmed"):
            await callback.answer("Запись не найдена или уже отменена.", show_alert=True)
            return
        master = appointment.master
        service = appointment.service
        user = await appointment.awaitable_attrs.user
    await state.clear()
    await state.update_data(
        appointment_id=appointment.id,
        master_id=master.id,
        master_name=master.name,
        service_id=service.id,
        service_name=service.name,
        duration=service.duration,
        price=appointment.price,
        is_rescheduling=True,
        phone=user.phone,
    )
    await state.set_state(BookingState.choosing_date)
    from handlers.booking_fsm import show_date_picker
    await show_date_picker(callback.message, state)
    await callback.answer()

@profile_router.callback_query(F.data.startswith("rem_confirm_"))
async def rem_confirm_app(callback: CallbackQuery):
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("Спасибо, ждём вас!")
