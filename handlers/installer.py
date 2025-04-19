from datetime import date, timedelta
from aiogram import Router, F
from aiogram.types import Message
from utils.tinkoff import init_payment
from aiogram.fsm.context import FSMContext
from states import InstallerRegistration
from keyboards import installer_menu
import db

installer_router = Router()


@installer_router.message(F.text == "Я рассрочник")
async def start_installer(msg: Message, state: FSMContext):
    await state.clear()
    inst = await db.get_installer_by_telegram(msg.from_user.id)

    if inst:
        # 🔐 Проверка доступа по дате
        if inst.get('access_until') and inst['access_until'] < date.today():
            await state.set_state(InstallerRegistration.waiting_for_payment)

            # 💳 Генерация ссылки через Tinkoff API (тестовая)
            payment_url = await init_payment(msg.from_user.id, 15000)

            return await msg.answer(
                f"⛔️ Ваш доступ истёк.\n\n"
                f"💳 Для продления доступа оплатите по ссылке:\n{payment_url or 'Ошибка генерации ссылки'}\n\n"
                f"✅ После оплаты доступ будет продлён автоматически."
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

    data = await state.get_data()
    full_name = data.get("full_name")

    # ⏳ Добавляем рассрочника с доступом на 3 дня
    await db.add_installer(msg.from_user.id, full_name, phone, trial_days=3)

    # 💳 Предлагаем оплату сразу (вместо пробного)
    payment_url = await init_payment(msg.from_user.id, 15000)

    await state.clear()
    await msg.answer(
        f"✅ Регистрация завершена.\n"
        f"🤓 Вам предоставлен пробный доступ на 3 дня.\n\n"
        f"💳 Или сразу оплатите доступ на 6 месяцев:\n{payment_url or 'Ошибка генерации ссылки'}",
        reply_markup=installer_menu()
    )