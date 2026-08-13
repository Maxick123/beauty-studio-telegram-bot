from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

ADMIN_TODAY = "📅 Записи на сегодня"
ADMIN_TOMORROW = "📅 Записи на завтра"
ADMIN_STATS = "📊 Статистика"
ADMIN_BROADCAST = "📣 Рассылка"
ADMIN_ALL = "📋 Все записи"

def admin_main_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=ADMIN_TODAY), KeyboardButton(text=ADMIN_TOMORROW)],
            [KeyboardButton(text=ADMIN_ALL)],
            [KeyboardButton(text=ADMIN_STATS), KeyboardButton(text=ADMIN_BROADCAST)]
        ],
        resize_keyboard=True
    )

def admin_appointment_kb(
    appointment_id: int,
    date_str: str = "",
    current_idx: int = 0,
    total: int = 1,
    status: str = "pending",
    client_telegram_id: int | None = None,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    scope = date_str or "single"
    if client_telegram_id:
        builder.row(InlineKeyboardButton(text="💬 Написать клиенту", url=f"tg://user?id={client_telegram_id}"))
    if status == "pending":
        builder.row(InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"adm_confirm_{appointment_id}"))
    if status in ("pending", "confirmed"):
        builder.row(InlineKeyboardButton(text="❌ Отменить", callback_data=f"adm_cancel_{appointment_id}_{scope}_{current_idx}_{total}"))
    if total > 1:
        nav = []
        if current_idx > 0:
            nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"adm_page_{date_str}_{current_idx - 1}"))
        nav.append(InlineKeyboardButton(text=f"{current_idx + 1} / {total}", callback_data="adm_counter"))
        if current_idx < total - 1:
            nav.append(InlineKeyboardButton(text="➡️", callback_data=f"adm_page_{date_str}_{current_idx + 1}"))
        builder.row(*nav)
    return builder.as_markup()
