from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

SUPPORT_FINISH = "✅ Завершить диалог"

def support_chat_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=SUPPORT_FINISH)]],
        resize_keyboard=True,
    )

def support_reply_kb(user_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="↩️ Ответить клиенту", callback_data=f"support_reply_{user_id}"))
    return builder.as_markup()
