from datetime import date, time
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

def booking_masters_kb(masters: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for master in masters:
        builder.row(InlineKeyboardButton(text=f"👩 {master.name}", callback_data=f"b_master_{master.id}"))
    builder.row(InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking"))
    return builder.as_markup()

def booking_dates_kb(
    dates: list[date],
    *,
    is_rescheduling: bool = False,
    page: int = 0,
    per_page: int = 8,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    weekdays = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    months = ["", "янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
    total_pages = max(1, (len(dates) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    visible_dates = dates[page * per_page:(page + 1) * per_page]
    for value in visible_dates:
        if value == date.today():
            label = "Сегодня"
        else:
            label = f"{weekdays[value.weekday()]}, {value.day} {months[value.month]}"
        builder.add(InlineKeyboardButton(text=label, callback_data=f"b_date_{value.isoformat()}"))
    builder.adjust(2)
    if total_pages > 1:
        navigation = []
        if page > 0:
            navigation.append(InlineKeyboardButton(text="⬅️", callback_data=f"b_dates_page_{page - 1}"))
        navigation.append(InlineKeyboardButton(text=f"{page + 1} / {total_pages}", callback_data="b_dates_counter"))
        if page < total_pages - 1:
            navigation.append(InlineKeyboardButton(text="➡️", callback_data=f"b_dates_page_{page + 1}"))
        builder.row(*navigation)
    if not is_rescheduling:
        builder.row(InlineKeyboardButton(text="◀️ Назад к мастерам", callback_data="b_back_master"))
    builder.row(InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking"))
    return builder.as_markup()

def booking_times_kb(times: list[time], *, page: int = 0, per_page: int = 9) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    total_pages = max(1, (len(times) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    visible_times = times[page * per_page:(page + 1) * per_page]
    for value in visible_times:
        builder.add(InlineKeyboardButton(text=f"🕙 {value:%H:%M}", callback_data=f"b_time_{value:%H:%M}"))
    builder.adjust(3)
    if total_pages > 1:
        navigation = []
        if page > 0:
            navigation.append(InlineKeyboardButton(text="⬅️", callback_data=f"b_times_page_{page - 1}"))
        navigation.append(InlineKeyboardButton(text=f"{page + 1} / {total_pages}", callback_data="b_times_counter"))
        if page < total_pages - 1:
            navigation.append(InlineKeyboardButton(text="➡️", callback_data=f"b_times_page_{page + 1}"))
        builder.row(*navigation)
    builder.row(InlineKeyboardButton(text="◀️ Выбрать другую дату", callback_data="b_back_date"))
    builder.row(InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking"))
    return builder.as_markup()

def phone_request_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="📱 Отправить номер телефона", request_contact=True)],
        [KeyboardButton(text="❌ Отмена")],
    ], resize_keyboard=True, one_time_keyboard=True)

def booking_confirm_kb(is_rescheduling: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    label = "✅ Подтвердить перенос" if is_rescheduling else "✅ Подтвердить запись"
    builder.row(InlineKeyboardButton(text=label, callback_data="b_confirm"))
    builder.row(InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking"))
    return builder.as_markup()
