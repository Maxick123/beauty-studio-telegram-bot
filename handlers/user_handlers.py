from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.filters import CommandStart

from database.engine import async_session
from database.requests import add_user, get_active_categories, get_services_by_category, get_service, get_all_masters, get_master
from keyboards.user_kbs import main_menu_kb, contact_menu_kb, categories_kb, services_kb, service_details_kb, masters_list_kb, master_details_kb, CONTACTS, SUPPORT, SERVICES, MASTERS

user_router = Router()

@user_router.message(CommandStart())
async def cmd_start(message: Message):
    async with async_session() as session:
        await add_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
    await message.answer(
        "<b>Добро пожаловать в Beauty Studio 💅</b>\n\nВыберите услугу, мастера или удобное время для записи.",
        reply_markup=main_menu_kb(),
    )

@user_router.message(F.text == CONTACTS)
async def show_contacts(message: Message):
    await message.answer(
        "<b>Beauty Studio</b>\n\n📍 Адрес: г. Москва, ул. Красивая, д. 1\n📞 Телефон: +7 (999) 123-45-67\n🕙 Ежедневно: 10:00–21:00",
        reply_markup=contact_menu_kb(),
    )

async def send_categories(target, edit: bool = False):
    async with async_session() as session:
        categories = await get_active_categories(session)
    text = "Выберите категорию услуг:"
    if edit:
        await target.edit_text(text, reply_markup=categories_kb(categories))
    else:
        await target.answer(text, reply_markup=categories_kb(categories))

@user_router.message(F.text == SERVICES)
async def show_categories(message: Message):
    await send_categories(message)

@user_router.callback_query(F.data == "back_to_categories")
async def back_to_categories_cq(callback: CallbackQuery):
    await send_categories(callback.message, edit=True)
    await callback.answer()

@user_router.callback_query(F.data.startswith("cat_"))
async def show_services(callback: CallbackQuery):
    try:
        category_index = int(callback.data.removeprefix("cat_"))
    except ValueError:
        await callback.answer("Некорректная категория.", show_alert=True)
        return
    async with async_session() as session:
        categories = await get_active_categories(session)
        if category_index not in range(len(categories)):
            await callback.answer("Категория больше недоступна.", show_alert=True)
            return
        category = categories[category_index]
        services = await get_services_by_category(session, category)
    await callback.message.edit_text(f"Услуги категории <b>{category}</b>:", reply_markup=services_kb(services))
    await callback.answer()

@user_router.callback_query(F.data.startswith("srv_"))
async def show_service_details(callback: CallbackQuery):
    service_id = int(callback.data.removeprefix("srv_"))
    async with async_session() as session:
        service = await get_service(session, service_id)
    if not service or not service.is_active:
        await callback.answer("Услуга больше недоступна.", show_alert=True)
        return
    await callback.message.edit_text(
        f"<b>{service.name}</b>\n\n{service.description or ''}\n\n⏱ {service.duration} минут\n💰 {service.price} ₽",
        reply_markup=service_details_kb(service.id),
    )
    await callback.answer()

@user_router.message(F.text == MASTERS)
async def show_masters_list(message: Message):
    async with async_session() as session:
        masters = await get_all_masters(session)
    await message.answer("Наши мастера:", reply_markup=masters_list_kb(masters))

@user_router.callback_query(F.data == "back_to_masters")
async def back_to_masters_cq(callback: CallbackQuery):
    async with async_session() as session:
        masters = await get_all_masters(session)
    if callback.message.photo:
        await callback.message.delete()
        await callback.message.answer("Наши мастера:", reply_markup=masters_list_kb(masters))
    else:
        await callback.message.edit_text("Наши мастера:", reply_markup=masters_list_kb(masters))
    await callback.answer()

@user_router.callback_query(F.data.startswith("master_"))
async def show_master_details(callback: CallbackQuery):
    master_id = int(callback.data.removeprefix("master_"))
    async with async_session() as session:
        master = await get_master(session, master_id)
    if not master or not master.is_active:
        await callback.answer("Мастер больше недоступен.", show_alert=True)
        return
    text = f"👩 <b>{master.name}</b>\n\n{master.description or ''}"
    if master.photo_id:
        await callback.message.delete()
        await callback.message.answer_photo(FSInputFile(master.photo_id), caption=text, reply_markup=master_details_kb(master.id))
    else:
        await callback.message.edit_text(text, reply_markup=master_details_kb(master.id))
    await callback.answer()
