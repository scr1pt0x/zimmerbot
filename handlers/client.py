from aiogram import Router, F
from aiogram.types import Message, ContentType, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.filters import CommandStart
from dateutil.relativedelta import relativedelta

from states import ClientCalcState, ClientState
from keyboards import main_menu, client_menu, send_phone_keyboard, project_info_keyboard
import db

client_router = Router()


@client_router.message(CommandStart())
async def start_cmd(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Выберите, кто вы:", reply_markup=main_menu())


@client_router.message(F.text == "Я клиент")
async def handle_client_entry(msg: Message, state: FSMContext):
    await state.clear()

    client_entries = await db.get_all_clients_by_telegram(msg.from_user.id)

    if not client_entries:
        await msg.answer(
            "Пожалуйста, отправьте ваш номер телефона. Нажмите кнопку ниже.\n"
            "🧪 Или нажмите кнопку ниже, если вы специалист ЮKassa."
        )
        return await msg.answer("👇👇👇", reply_markup=send_phone_keyboard)

    # Если есть хотя бы один полноценный клиент — заходим
    activated = next((c for c in client_entries if c['full_name'] != 'Ожидание'), None)
    if activated:
        return await msg.answer(f"Добро пожаловать, {activated['full_name']}!", reply_markup=client_menu())

    # Если все записи — 'Ожидание'
    return await msg.answer("Вы зарегистрированы, но ещё не активированы. Ожидайте, пока вас подтвердит рассрочник.")


@client_router.message(F.text == "🧪 Я тестер ЮKassa (клиент)")
async def tester_access_client(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("✅ Добро пожаловать в меню клиента, специалист ЮKassa!", reply_markup=client_menu())


@client_router.message(F.contact)
async def handle_contact(msg: Message):
    phone = msg.contact.phone_number.replace('+7', '7') \
        .replace(' ', '').replace('(', '').replace(')', '').replace('-', '')

    client_entries = await db.get_clients_by_phone(phone)

    if client_entries:
        updated = False
        for client in client_entries:
            if not client['telegram_id']:
                await db.update_client_telegram(phone, msg.from_user.id, client['installer_id'])
                updated = True

        # Повторно получаем после обновления
        client_entries = await db.get_clients_by_phone(phone)

        activated = next((c for c in client_entries if c['telegram_id'] == msg.from_user.id and c['full_name'] != 'Ожидание'), None)
        if activated:
            return await msg.answer(f"Добро пожаловать, {activated['full_name']}!", reply_markup=client_menu())

        if any(c['telegram_id'] == msg.from_user.id and c['full_name'] == 'Ожидание' for c in client_entries):
            return await msg.answer("Вы зарегистрированы, ожидайте активации.")

        return await msg.answer("Ваш номер принят. Ожидайте, пока рассрочник добавит вас в систему.")

    else:
        await db.add_client(None, "Ожидание", phone, msg.from_user.id)
        await msg.answer("Ваш номер принят. Ожидайте, пока рассрочник добавит вас в систему.")


@client_router.message(F.text == "📂 Мои рассрочки")
async def my_installments(msg: Message, state: FSMContext):
    await state.clear()

    user = await db.get_installer_by_telegram(msg.from_user.id)
    if user:
        return await msg.answer("Вы — рассрочник. Используйте своё меню.")

    client_entries = await db.get_all_clients_by_telegram(msg.from_user.id)
    if not client_entries:
        return await msg.answer("У вас нет активных рассрочек.")

    for client in client_entries:
        if client['full_name'] == 'Ожидание':
            continue

        installer = await db.get_installer_by_id(client['installer_id'])
        inst = await db.get_installment_by_client_id(client['id'])
        if not inst:
            continue

        payments = await db.get_payments_by_installment(inst['id'])
        confirmed = [p for p in payments if p['is_confirmed']]
        total_paid = sum(p['amount'] for p in confirmed)

        remaining = int(round(inst['remaining_amount']))
        monthly = int(round(inst['monthly_payment']))
        total = int(round(inst['total_amount']))
        paid = int(round(total_paid))

        next_pay = inst['start_date'] + relativedelta(months=len(confirmed))
        delay_days = (msg.date.date() - next_pay).days if (msg.date.date() > next_pay) else 0

        if remaining == 0:
            status = "🎉 Вы полностью погасили рассрочку. Спасибо!"
        else:
            status = f"📅 Следующий платёж: {next_pay}"

        delay_info = f"⚠️ Просрочка: {delay_days} дн.\n" if delay_days > 0 else ""

        resp = (
            f"🧑‍💼 Рассрочка от: {installer['full_name']}\n"
            f"🛒 Товар: {inst['item_name']}\n"
            f"📦 Сумма: {total} ₽ | {inst['months']} мес.\n"
            f"💸 Платёж/мес: {monthly} ₽\n"
            f"💵 Оплачено: {paid} ₽\n"
            f"💰 Остаток: {remaining} ₽\n"
            f"{delay_info}"
            f"{status}"
        )

        await msg.answer(resp)

    await msg.answer("Это все ваши активные рассрочки.")


@client_router.message(F.text == "💸 История платежей")
async def payment_history(msg: Message, state: FSMContext):
    await state.clear()

    user = await db.get_installer_by_telegram(msg.from_user.id)
    if user:
        return await msg.answer("Вы — рассрочник. Используйте своё меню.")

    client_entries = await db.get_all_clients_by_telegram(msg.from_user.id)
    if not client_entries:
        return await msg.answer("У вас нет активных рассрочек.")

    for client in client_entries:
        if client['full_name'] == 'Ожидание':
            continue

        inst = await db.get_installment_by_client_id(client['id'])
        if not inst:
            continue

        payments = await db.get_payments_by_installment(inst['id'])
        if not payments:
            await msg.answer(f"📟 Рассрочка от: {client['full_name']}\nОплат пока не зафиксировано.")
            continue

        lines = [
            f"{p['paid_at']}: {int(p['amount'])} ₽ {'✅' if p['is_confirmed'] else '🌁 Ожидает подтверждения'}"
            for p in payments
        ]

        await msg.answer(f"📟 Рассрочка от: {client['full_name']}\n" + "\n".join(lines))

    await msg.answer("Это все ваши истории оплат.")


# Отправить чек
@client_router.message(F.text == "📤 Отправить чек")
async def send_proof(msg: Message, state: FSMContext):
    await state.clear()
    user = await db.get_installer_by_telegram(msg.from_user.id)
    if user:
        return await msg.answer("Вы — рассрочник. Отправка чеков не доступна.")

    await state.set_state(ClientState.verified)  # ← 🔥 ОБЯЗАТЕЛЬНО

    await msg.answer("Прикрепите скрин или PDF-файл оплаты.")


@client_router.message(F.content_type.in_([ContentType.PHOTO, ContentType.DOCUMENT]), ClientState.verified)
async def receive_proof(msg: Message):
    client = await db.get_client_by_telegram(msg.from_user.id)
    if not client:
        return await msg.answer("Вы не зарегистрированы.")
    inst = await db.get_installment_by_client_id(client['id'])
    if not inst:
        return await msg.answer("У вас нет активной рассрочки.")
    file_id = msg.photo[-1].file_id if msg.photo else msg.document.file_id
    await db.add_payment(inst['id'], 0, is_confirmed=False, proof=file_id)
    await msg.answer("Чек получен. Ожидайте подтверждения.")


# Рассчитать рассрочку (гостевой/клиент)
@client_router.message(F.text == "📈 Рассчитать рассрочку")
async def calc_entry(msg: Message, state: FSMContext):
    await state.clear()
    user = await db.get_installer_by_telegram(msg.from_user.id)
    if user:
        return await msg.answer("Вы — рассрочник. Используйте своё меню для расчёта.")
    client = await db.get_client_by_telegram(msg.from_user.id)
    if client and client['full_name'] != 'Ожидание':
        await state.update_data(is_guest=False)
        await msg.answer("Введите сумму товара:")
    else:
        await state.update_data(is_guest=True)
        await msg.answer("Гостевой режим: введите сумму товара:")
    await state.set_state(ClientCalcState.waiting_for_amount)


@client_router.message(ClientCalcState.waiting_for_amount, F.text.isdigit())
async def calc_amount(msg: Message, state: FSMContext):
    await state.update_data(amount=int(msg.text))
    await msg.answer("Введите срок рассрочки в месяцах (1–12):")
    await state.set_state(ClientCalcState.waiting_for_months)


@client_router.message(ClientCalcState.waiting_for_months, F.text.isdigit())
async def calc_months(msg: Message, state: FSMContext):
    data = await state.get_data()
    months = int(msg.text)
    if not 1 <= months <= 12:
        return await msg.answer("Срок — от 1 до 12 месяцев.")
    amount = data['amount']
    client = await db.get_client_by_telegram(msg.from_user.id)
    if client and client['installer_id']:
        rate = await db.get_installer_rate(client['installer_id'], months)
    else:
        rate = round(months * 4, 2)

    rate = float(rate)

    total = round(amount + (amount * rate / 100), 2)
    first = round(total * 0.3, 2)
    remaining = round(total - first, 2)
    monthly = round(remaining / months, 2)

    await state.update_data(months=months, total=total, monthly=monthly)

    await msg.answer(
        f"Рассрочка с 30% взносом:\n"
        f"💵 Сумма: {int(total)} ₽\n"
        f"🔹 Взнос: {int(first)} ₽\n"
        f"🔹 Остаток: {int(remaining)} ₽\n"
        f"🔹 Платёж/мес: {int(monthly)} ₽"
    )
    await msg.answer(
        f"Рассрочка без взноса:\n"
        f"🔹 Платёж/мес: {int(round(total / months))} ₽"
    )

    btn = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Своим взносом"), KeyboardButton(text="🔙 Назад")]],
        resize_keyboard=True
    )
    await msg.answer("Хотите ввести свой взнос?", reply_markup=btn)
    await state.set_state(ClientCalcState.wait_option_after_calc)


@client_router.message(ClientCalcState.wait_option_after_calc, F.text == "Своим взносом")
async def custom_first_start(msg: Message, state: FSMContext):
    await msg.answer("Введите сумму первого взноса:")
    await state.set_state(ClientCalcState.custom_first_payment)


@client_router.message(ClientCalcState.custom_first_payment)
async def custom_first_calc(msg: Message, state: FSMContext):
    data = await state.get_data()
    try:
        custom = float(msg.text.replace(",", "."))
    except ValueError:
        return await msg.answer("⚠️ Введите сумму числом.")

    total = data['total']
    months = data['months']

    if custom >= total:
        return await msg.answer("Взнос не может быть больше или равен общей сумме!")

    remaining = round(total - custom, 2)
    monthly = round(remaining / months, 2)

    await msg.answer(f"🔹 Остаток: {int(remaining)} ₽\n🔹 Платёж/мес: {int(monthly)} ₽")
    await state.clear()


@client_router.message(F.text == "🔙 Назад")
async def back_from_calc(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Главное меню:", reply_markup=main_menu())


#Пункты в главном меню
@client_router.message(F.text == "ℹ️ О проекте")
async def show_project_info_menu(msg: Message):
    await msg.answer("Выберите раздел:", reply_markup=project_info_keyboard)


@client_router.message(F.text == "🛡 Политика безопасности")
async def show_security(msg: Message):
    await msg.answer(
        "<b>🛡 Политика безопасности</b>\n\n"
        "Все операции выполняются по защищённому протоколу Telegram API (HTTPS).\n"
        "Telegram ID используется как единственный способ идентификации.\n"
        "Доступ к кабинету ограничен по токену и Telegram ID.",
        parse_mode="HTML"
    )


@client_router.message(F.text == "🔒 Политика конфиденциальности")
async def show_privacy(msg: Message):
    await msg.answer(
        "<b>🔒 Политика конфиденциальности</b>\n\n"
        "Бот «Рассрочник» обрабатывает персональные данные (ФИО, телефон, паспорт) "
        "только для целей оформления рассрочек.\n"
        "Данные не передаются третьим лицам и не используются для рекламы.\n"
        "Обработка производится в соответствии с ФЗ №152 от 27.07.2006.",
        parse_mode="HTML"
    )


@client_router.message(F.text == "📃 Условия предоставления сервиса")
async def show_terms(msg: Message):
    await msg.answer(
        "<b>📃 Условия предоставления сервиса</b>\n\n"
        "Используя бота «Рассрочник», вы соглашаетесь с тем, что сервис не гарантирует 100% результат.\n"
        "Бот предназначен для автоматизации и удобства, но решение о покупке пользованием сервиса принимает пользователь.",
        parse_mode="HTML"
    )


@client_router.message(F.text == "⚠️ Отказ от ответственности")
async def show_disclaimer(msg: Message):
    await msg.answer(
        "<b>⚠️ Отказ от ответственности</b>\n\n"
        "Бот не несёт ответственности за действия третьих лиц, отказ Telegram или сбои подключения.\n"
        "Пользователь несёт полную ответственность за вводимые данные и операции.",
        parse_mode="HTML"
    )


@client_router.message(F.text == "ℹ️ О боте")
async def show_about_bot(msg: Message):
    await msg.answer(
        "<b>ℹ️ О боте</b>\n\n"
        "«Рассрочник» — интеллектуальный Telegram-сервис для оформления рассрочек, "
        "управления клиентами и автоматизации работы рассрочника.\n\n"
        "Разработан специально для тех, кто выдаёт товары или услуги в рассрочку, "
        "а также для их клиентов, которым удобно отслеживать оплату и получать напоминания.\n\n"
        "Все процессы — от добавления клиента до подтверждения платежа — происходят прямо в Telegram, "
        "без сайтов, приложений и лишнего шума.\n\n"
        "Разработчик Scriptox. Без лишнего. Только результат.",
        parse_mode="HTML"
    )