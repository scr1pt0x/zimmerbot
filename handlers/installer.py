from datetime import date
from aiogram import Router, F
from aiogram.types import Message, ContentType, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from states import InstallerRegistration
from keyboards import installer_menu, main_menu
import db

installer_router = Router()

@installer_router.message(F.text == "Я рассрочник")
async def start_installer(msg: Message, state: FSMContext):
    await state.clear()
    inst = await db.get_installer_by_telegram(msg.from_user.id)

    if inst:
        # 🔐 Проверка access_until (продление)
        if inst.get('access_until') and date.today() > inst['access_until']:
            await state.set_state(InstallerRegistration.waiting_for_payment)
            return await msg.answer(
                "⛔ Ваш доступ истёк.\n\n"
                "💳 Оплатите 15 000 ₽ через ссылку ЮKassa (будет выдана позже)"
            )

        return await msg.answer(f"Добро пожаловать, {inst['full_name']}!", reply_markup=installer_menu())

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

    await msg.answer(
        "💳 Оплатите 15 000 ₽ через ссылку ЮKassa (будет выдана позже)",
        reply_markup=ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="🧪 Я тестер ЮKassa")]
            ],
            resize_keyboard=True
        )
    )

    await state.set_state(InstallerRegistration.waiting_for_payment)
