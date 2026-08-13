import logging
from html import escape

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from config import ADMIN_IDS
from keyboards.user_kbs import SUPPORT, main_menu_kb
from keyboards.admin_kbs import admin_main_kb
from keyboards.support_kbs import SUPPORT_FINISH, support_chat_kb, support_reply_kb
from utils.fsm_states import SupportState

support_router = Router()

async def open_support_chat(target, state: FSMContext, appointment_id: int | None = None):
    await state.clear()
    await state.set_state(SupportState.user_message)
    await state.update_data(support_appointment_id=appointment_id)
    context = f" по записи #{appointment_id}" if appointment_id else ""
    await target.answer(
        f"💬 <b>Связь с администратором{context}</b>\n\n"
        "Напишите сообщение здесь. Можно отправить текст, фотографию или документ — администратор ответит прямо в этом боте.",
        reply_markup=support_chat_kb(),
    )

@support_router.message(F.text == SUPPORT)
async def start_support_from_menu(message: Message, state: FSMContext):
    await open_support_chat(message, state)

@support_router.callback_query(F.data.startswith("contact_admin_"))
async def start_support_from_appointment(callback: CallbackQuery, state: FSMContext):
    appointment_id = int(callback.data.removeprefix("contact_admin_"))
    await open_support_chat(callback.message, state, appointment_id)
    await callback.answer()

@support_router.message(SupportState.user_message)
async def forward_to_admin(message: Message, state: FSMContext, bot: Bot):
    if message.text == SUPPORT_FINISH or message.text == "/cancel":
        await state.clear()
        await message.answer("Диалог с администратором завершён.", reply_markup=main_menu_kb())
        return
    data = await state.get_data()
    appointment_id = data.get("support_appointment_id")
    name = escape(message.from_user.full_name or message.from_user.username or "Без имени")
    context = f"\n📋 Запись: #{appointment_id}" if appointment_id else ""
    delivered = 0
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(
                admin_id,
                f"💬 <b>Новое сообщение клиента</b>\n"
                f"👤 {name}\n🆔 <code>{message.from_user.id}</code>{context}",
                reply_markup=support_reply_kb(message.from_user.id),
            )
            await bot.copy_message(
                chat_id=admin_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id,
            )
            delivered += 1
        except Exception:
            logging.exception("Не удалось переслать обращение администратору %s", admin_id)
    if delivered:
        await message.answer("✅ Сообщение отправлено администратору. Можете написать ещё или завершить диалог.")
    else:
        await message.answer("Не удалось доставить сообщение. Попробуйте немного позже.")

@support_router.callback_query(F.data.startswith("support_reply_"))
async def start_admin_reply(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Недостаточно прав.", show_alert=True)
        return
    user_id = int(callback.data.removeprefix("support_reply_"))
    await state.clear()
    await state.set_state(SupportState.admin_reply)
    await state.update_data(support_target_user_id=user_id)
    await callback.message.answer(
        f"Введите ответ клиенту <code>{user_id}</code>. Можно отправить текст, фотографию или документ.\nОтмена: /cancel"
    )
    await callback.answer()

@support_router.message(SupportState.admin_reply)
async def deliver_admin_reply(message: Message, state: FSMContext, bot: Bot):
    if message.from_user.id not in ADMIN_IDS:
        return
    if message.text == "/cancel":
        await state.clear()
        await message.answer("Ответ отменён.", reply_markup=admin_main_kb())
        return
    data = await state.get_data()
    user_id = data["support_target_user_id"]
    try:
        await bot.send_message(user_id, "💬 <b>Ответ администратора:</b>")
        await bot.copy_message(
            chat_id=user_id,
            from_chat_id=message.chat.id,
            message_id=message.message_id,
        )
    except Exception:
        await message.answer("Не удалось доставить ответ клиенту.", reply_markup=admin_main_kb())
    else:
        await message.answer("✅ Ответ отправлен клиенту.", reply_markup=admin_main_kb())
    await state.clear()
