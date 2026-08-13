from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

def appointment_kb(appointment_id: int, current_idx: int = 0, total: int = 1) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if total > 1:
        navigation = []
        if current_idx > 0:
            navigation.append(InlineKeyboardButton(text="⬅️", callback_data=f"myapp_page_{current_idx - 1}"))
        navigation.append(InlineKeyboardButton(text=f"{current_idx + 1} / {total}", callback_data="myapp_counter"))
        if current_idx < total - 1:
            navigation.append(InlineKeyboardButton(text="➡️", callback_data=f"myapp_page_{current_idx + 1}"))
        builder.row(*navigation)
    builder.row(InlineKeyboardButton(text="💬 Связаться с нами", callback_data=f"contact_admin_{appointment_id}"))
    builder.row(InlineKeyboardButton(text="🔄 Перенести", callback_data=f"reschedule_{appointment_id}"))
    builder.row(InlineKeyboardButton(text="❌ Отменить", callback_data=f"cancelapp_{appointment_id}"))
    return builder.as_markup()

def confirm_cancel_kb(appointment_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="Да, отменить", callback_data=f"confirm_cancel_{appointment_id}"))
    builder.row(InlineKeyboardButton(text="Нет, оставить", callback_data="keep_app"))
    return builder.as_markup()

def reminder_kb(appointment_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="✅ Я приду", callback_data=f"rem_confirm_{appointment_id}"))
    builder.row(
        InlineKeyboardButton(text="🔄 Перенести", callback_data=f"reschedule_{appointment_id}"),
        InlineKeyboardButton(text="❌ Отменить", callback_data=f"cancelapp_{appointment_id}")
    )
    return builder.as_markup()
