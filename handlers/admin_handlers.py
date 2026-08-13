from datetime import date, timedelta
from html import escape

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from config import ADMIN_IDS
from database.engine import async_session
from database.models import Appointment, User
from database.requests import get_appointment
from keyboards.admin_kbs import (
    admin_main_kb,
    admin_appointment_kb,
    ADMIN_TODAY,
    ADMIN_TOMORROW,
    ADMIN_ALL,
    ADMIN_STATS,
    ADMIN_BROADCAST,
)
from utils.fsm_states import AdminState

admin_router = Router()

STATUS_TEXT = {
    "pending": "⏳ Ожидает подтверждения",
    "confirmed": "✅ Подтверждена",
    "cancelled": "❌ Отменена",
    "completed": "🏁 Завершена",
}

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

async def load_appointments(session, target_date: date | None = None, all_records: bool = False):
    stmt = select(Appointment).options(
        selectinload(Appointment.user),
        selectinload(Appointment.service),
        selectinload(Appointment.master),
    )
    if target_date:
        stmt = stmt.where(Appointment.date == target_date)
    elif not all_records:
        stmt = stmt.where(Appointment.date >= date.today())
    stmt = stmt.order_by(Appointment.date.desc() if all_records else Appointment.date, Appointment.start_time)
    return list((await session.execute(stmt)).scalars())

def appointment_card(appointment: Appointment) -> str:
    user = appointment.user
    username = f"@{escape(user.username)}" if user.username else "не указан"
    return (
        f"<b>Запись #{appointment.id}</b>\n"
        f"{STATUS_TEXT.get(appointment.status, escape(appointment.status))}\n\n"
        f"📅 <b>{appointment.date:%d.%m.%Y}</b>\n"
        f"🕙 {appointment.start_time:%H:%M}–{appointment.end_time:%H:%M}\n"
        f"💅 {escape(appointment.service.name)}\n"
        f"👩 Мастер: {escape(appointment.master.name)}\n"
        f"💰 {appointment.price} ₽\n\n"
        f"👤 Клиент: {escape(user.full_name or 'Без имени')}\n"
        f"🔗 Telegram: {username}\n"
        f"🆔 Telegram ID: <code>{user.telegram_id}</code>\n"
        f"📞 {escape(user.phone or 'Телефон не указан')}\n"
        f"🗓 Создана: {appointment.created_at:%d.%m.%Y %H:%M}"
    )

async def render_admin_card(message, appointments: list[Appointment], index: int, scope: str, edit: bool = False):
    if not appointments:
        text = "Записей нет."
        if edit:
            await message.edit_text(text)
        else:
            await message.answer(text)
        return
    index = max(0, min(index, len(appointments) - 1))
    appointment = appointments[index]
    markup = admin_appointment_kb(
        appointment.id,
        date_str=scope,
        current_idx=index,
        total=len(appointments),
        status=appointment.status,
        client_telegram_id=appointment.user.telegram_id,
    )
    text = appointment_card(appointment)
    if edit:
        await message.edit_text(text, reply_markup=markup)
    else:
        await message.answer(text, reply_markup=markup)

@admin_router.message(Command("admin"))
async def cmd_admin(message: Message):
    if is_admin(message.from_user.id):
        await message.answer("Панель администратора.", reply_markup=admin_main_kb())

@admin_router.message(F.text.in_((ADMIN_TODAY, ADMIN_TOMORROW)))
async def show_day_appointments(message: Message):
    if not is_admin(message.from_user.id):
        return
    target = date.today() + timedelta(days=message.text == ADMIN_TOMORROW)
    async with async_session() as session:
        appointments = await load_appointments(session, target_date=target)
    if not appointments:
        await message.answer(f"На {target:%d.%m.%Y} записей нет.")
        return
    await render_admin_card(message, appointments, 0, target.isoformat())

@admin_router.message(F.text == ADMIN_ALL)
async def show_all_appointments(message: Message):
    if not is_admin(message.from_user.id):
        return
    async with async_session() as session:
        appointments = await load_appointments(session, all_records=True)
    await render_admin_card(message, appointments, 0, "all")

@admin_router.callback_query(F.data.startswith("adm_page_"))
async def paginate_admin_appointments(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    payload = callback.data.removeprefix("adm_page_")
    scope, index_text = payload.rsplit("_", 1)
    index = int(index_text)
    async with async_session() as session:
        if scope == "all":
            appointments = await load_appointments(session, all_records=True)
        else:
            appointments = await load_appointments(session, target_date=date.fromisoformat(scope))
    await render_admin_card(callback.message, appointments, index, scope, edit=True)
    await callback.answer()

@admin_router.callback_query(F.data == "adm_counter")
async def admin_counter(callback: CallbackQuery):
    if is_admin(callback.from_user.id):
        await callback.answer("Используйте стрелки для переключения записей.")

@admin_router.callback_query(F.data.startswith("adm_confirm_"))
async def confirm_appointment(callback: CallbackQuery, bot: Bot):
    if not is_admin(callback.from_user.id):
        return
    appointment_id = int(callback.data.removeprefix("adm_confirm_"))
    async with async_session() as session:
        appointment = await get_appointment(session, appointment_id)
        if not appointment or appointment.status != "pending":
            await callback.answer("Запись уже обработана или не найдена.", show_alert=True)
            return
        appointment.status = "confirmed"
        user = await appointment.awaitable_attrs.user
        service = await appointment.awaitable_attrs.service
        master = await appointment.awaitable_attrs.master
        await session.commit()
        client_id = user.telegram_id
        client_text = (
            f"✅ <b>Ваша запись подтверждена!</b>\n\n"
            f"📅 {appointment.date:%d.%m.%Y} в {appointment.start_time:%H:%M}\n"
            f"💅 {escape(service.name)}\n👩 Мастер: {escape(master.name)}\n\n"
            f"Ждём вас в Beauty Studio!"
        )
    delivered = True
    try:
        await bot.send_message(client_id, client_text)
    except Exception:
        delivered = False
    remaining_rows = []
    if callback.message.reply_markup:
        for row in callback.message.reply_markup.inline_keyboard:
            filtered = [button for button in row if not (button.callback_data or "").startswith("adm_confirm_")]
            if filtered:
                remaining_rows.append(filtered)
    markup = InlineKeyboardMarkup(inline_keyboard=remaining_rows) if remaining_rows else None
    await callback.message.edit_text(
        callback.message.html_text + "\n\n✅ <b>Подтверждено администратором</b>",
        reply_markup=markup,
    )
    await callback.answer("Клиенту отправлено уведомление." if delivered else "Запись подтверждена, но клиенту не удалось доставить уведомление.", show_alert=not delivered)

@admin_router.callback_query(F.data.startswith("adm_cancel_"))
async def request_cancel_reason(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    parts = callback.data.removeprefix("adm_cancel_").split("_", 3)
    appointment_id = int(parts[0])
    scope = parts[1] if len(parts) > 1 else "single"
    current_idx = int(parts[2]) if len(parts) > 2 else 0
    total = int(parts[3]) if len(parts) > 3 else 1
    async with async_session() as session:
        appointment = await get_appointment(session, appointment_id)
    if not appointment or appointment.status not in ("pending", "confirmed"):
        await callback.answer("Запись уже обработана или не найдена.", show_alert=True)
        return
    await state.set_state(AdminState.waiting_for_cancel_reason)
    await state.update_data(
        cancel_app_id=appointment_id,
        cancel_message_id=callback.message.message_id,
        cancel_scope=scope,
        cancel_index=current_idx,
        cancel_total=total,
    )
    await callback.message.answer(
        f"❌ Отмена записи #{appointment_id}\n\nВведите причину — она будет отправлена клиенту.\nДля выхода: /cancel"
    )
    await callback.answer()

@admin_router.message(AdminState.waiting_for_cancel_reason, F.text)
async def process_cancel_reason(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        return
    if message.text == "/cancel":
        data = await state.get_data()
        appointment_id = data.get("cancel_app_id")
        source_message_id = data.get("cancel_message_id")
        if appointment_id and source_message_id:
            async with async_session() as session:
                appointment = await get_appointment(session, appointment_id)
                if appointment:
                    await appointment.awaitable_attrs.user
            if appointment and appointment.status in ("pending", "confirmed"):
                try:
                    await bot.edit_message_reply_markup(
                        chat_id=message.chat.id,
                        message_id=source_message_id,
                        reply_markup=admin_appointment_kb(
                            appointment_id,
                            data.get("cancel_scope", "single"),
                            data.get("cancel_index", 0),
                            data.get("cancel_total", 1),
                            appointment.status,
                            appointment.user.telegram_id,
                        ),
                    )
                except Exception:
                    pass
        await state.clear()
        await message.answer("Отмена записи прервана.", reply_markup=admin_main_kb())
        return
    reason = message.text.strip()
    if len(reason) < 3:
        await message.answer("Укажите понятную причину отмены.")
        return
    data = await state.get_data()
    appointment_id = data["cancel_app_id"]
    async with async_session() as session:
        appointment = await get_appointment(session, appointment_id)
        if not appointment or appointment.status not in ("pending", "confirmed"):
            await state.clear()
            await message.answer("Запись уже обработана или не найдена.", reply_markup=admin_main_kb())
            return
        appointment.status = "cancelled"
        user = await appointment.awaitable_attrs.user
        service = await appointment.awaitable_attrs.service
        await session.commit()
        client_id = user.telegram_id
        client_text = (
            f"❌ <b>Ваша запись отменена администратором</b>\n\n"
            f"📅 {appointment.date:%d.%m.%Y} в {appointment.start_time:%H:%M}\n"
            f"💅 {escape(service.name)}\n\n"
            f"<b>Причина:</b> {escape(reason)}"
        )
    delivered = True
    try:
        await bot.send_message(client_id, client_text)
    except Exception:
        delivered = False
    try:
        await bot.edit_message_reply_markup(
            chat_id=message.chat.id,
            message_id=data.get("cancel_message_id"),
            reply_markup=admin_appointment_kb(
                appointment_id,
                data.get("cancel_scope", "single"),
                data.get("cancel_index", 0),
                data.get("cancel_total", 1),
                "cancelled",
                client_id,
            ),
        )
    except Exception:
        pass
    await state.clear()
    result = "Запись отменена, причина отправлена клиенту." if delivered else "Запись отменена, но сообщение клиенту не доставлено."
    await message.answer(result, reply_markup=admin_main_kb())

@admin_router.message(F.text == ADMIN_STATS)
async def show_statistics(message: Message):
    if not is_admin(message.from_user.id):
        return
    async with async_session() as session:
        users = (await session.execute(select(func.count(User.id)))).scalar_one()
        active = (await session.execute(select(func.count(Appointment.id)).where(Appointment.status.in_(("pending", "confirmed"))))).scalar_one()
        pending = (await session.execute(select(func.count(Appointment.id)).where(Appointment.status == "pending"))).scalar_one()
    await message.answer(f"<b>Статистика</b>\n\nКлиентов: {users}\nАктивных записей: {active}\nОжидают подтверждения: {pending}")

@admin_router.message(F.text == ADMIN_BROADCAST)
async def start_broadcast(message: Message, state: FSMContext):
    if is_admin(message.from_user.id):
        await state.set_state(AdminState.entering_broadcast)
        await message.answer("Отправьте текст рассылки. Отмена: /cancel")

@admin_router.message(AdminState.entering_broadcast, F.text)
async def send_broadcast(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        return
    if message.text == "/cancel":
        await state.clear()
        await message.answer("Рассылка отменена.", reply_markup=admin_main_kb())
        return
    async with async_session() as session:
        telegram_ids = list((await session.execute(select(User.telegram_id))).scalars())
    sent = 0
    for telegram_id in telegram_ids:
        try:
            await bot.send_message(telegram_id, message.text)
            sent += 1
        except Exception:
            pass
    await state.clear()
    await message.answer(f"Рассылка завершена: {sent} получателей.", reply_markup=admin_main_kb())
