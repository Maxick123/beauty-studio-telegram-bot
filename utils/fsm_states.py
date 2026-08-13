from aiogram.fsm.state import StatesGroup, State

class BookingState(StatesGroup):
    choosing_service = State()
    choosing_master = State()
    choosing_date = State()
    choosing_time = State()
    entering_phone = State()
    confirming_booking = State()

class AdminState(StatesGroup):
    waiting_for_cancel_reason = State()
    entering_broadcast = State()

class SupportState(StatesGroup):
    user_message = State()
    admin_reply = State()
