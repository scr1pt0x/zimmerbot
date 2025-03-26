from aiogram import Router, F
from aiogram.types import Message, ContentType
from aiogram.fsm.context import FSMContext
from states import InstallerRegistration
from keyboards import installer_menu, main_menu
import db

installer_router = Router()

@installer_router.message(F.text == "Я рассрочник")
async def start_installer(msg: Message, state: FSMContext):
    await state.clear()
    exists = await db.get_installer_by_telegram(msg.from_user.id)
    if exists:
        return await msg.answer(f"Добро пожаловать, {exists['full_name']}!", reply_markup=installer_menu())
    await msg.answer("Введите ваше ФИО:")
    await state.set_state(InstallerRegistration.waiting_for_full_name)

@installer_router.message(F.text, InstallerRegistration.waiting_for_full_name)
async def get_full_name(msg: Message, state: FSMContext):
    await state.update_data(full_name=msg.text.strip())
    await msg.answer("Введите ваш номер телефона:")
    await state.set_state(InstallerRegistration.waiting_for_phone_number)

@installer_router.message(F.text, InstallerRegistration.waiting_for_phone_number)
async def get_phone(msg: Message, state: FSMContext):
    phone = ''.join(c for c in msg.text if c.isdigit())
    await state.update_data(phone=phone)
    await msg.answer("Оплатите по ссылке: https://www.tbank.ru/cf/Ai6v3w49ZYn")
    await msg.answer("Теперь прикрепите чек (фото или PDF-файл):")
    await state.set_state(InstallerRegistration.waiting_for_payment_proof)

@installer_router.message(F.content_type.in_([ContentType.PHOTO, ContentType.DOCUMENT]), InstallerRegistration.waiting_for_payment_proof)
async def get_payment_file(msg: Message, state: FSMContext):
    data = await state.get_data()
    file_id = msg.photo[-1].file_id if msg.photo else msg.document.file_id

    await db.add_installer_request(
        telegram_id=msg.from_user.id,
        full_name=data['full_name'],
        phone_number=data['phone']
    )
    await db.attach_payment_proof(msg.from_user.id, file_id)

    await msg.answer("Заявка отправлена администратору. Ожидайте подтверждения.", reply_markup=main_menu())

    try:
        admin_ids = await db.get_admin_ids()
        for admin_id in admin_ids:
            await msg.bot.send_message(
                admin_id,
                f"📥 Новая заявка в рассрочники от {data['full_name']}\nОткрой панель: FSB7m3a5g01FSB."
            )
    except Exception as e:
        print(f"[admin notify error] {e}")

    await state.clear()