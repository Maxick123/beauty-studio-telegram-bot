from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

BOOK = "📅 Записаться"
MY_APPOINTMENTS = "👤 Мои записи"
SERVICES = "💅 Услуги и цены"
MASTERS = "✨ Наши мастера"
CONTACTS = "📍 Контакты"
SUPPORT = "💬 Связаться с нами"

def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text=BOOK)],
        [KeyboardButton(text=MY_APPOINTMENTS), KeyboardButton(text=SERVICES)],
        [KeyboardButton(text=MASTERS), KeyboardButton(text=CONTACTS)],
        [KeyboardButton(text=SUPPORT)],
    ], resize_keyboard=True)

def contact_menu_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🗺 Открыть карту", url="https://maps.google.com"))
    return builder.as_markup()

def categories_kb(categories: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for index, category in enumerate(categories):
        builder.row(InlineKeyboardButton(text=category, callback_data=f"cat_{index}"))
    return builder.as_markup()

def services_kb(services: list, *, prefix: str = "srv") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for service in services:
        builder.row(InlineKeyboardButton(text=f"{service.name} — {service.price} ₽", callback_data=f"{prefix}_{service.id}"))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_categories"))
    return builder.as_markup()

def service_details_kb(service_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📅 Записаться", callback_data=f"book_srv_{service_id}"))
    builder.row(InlineKeyboardButton(text="◀️ К услугам", callback_data="back_to_categories"))
    return builder.as_markup()

def masters_list_kb(masters: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for master in masters:
        builder.row(InlineKeyboardButton(text=master.name, callback_data=f"master_{master.id}"))
    return builder.as_markup()

def master_details_kb(master_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📅 Записаться к мастеру", callback_data=f"book_master_{master_id}"))
    builder.row(InlineKeyboardButton(text="◀️ К списку мастеров", callback_data="back_to_masters"))
    return builder.as_markup()
