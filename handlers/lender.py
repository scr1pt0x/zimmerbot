from aiogram import filters
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from aiogram import Router, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, CallbackQuery, InlineKeyboardMarkup, \
    InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from keyboards import installer_menu, main_menu
from states import AddClient, UpdateRate, CheckClient, OrderItem, ReminderState, AutoNotifyToggle, BalanceAdjust, \
    LenderCalcState, ConfirmCheck, PaymentConfirm
from dateutil.relativedelta import relativedelta
import db

lender_router = Router()


# Назад из любого состояния
@lender_router.message(F.text == "◀️ Назад")
async def lender_back(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Меню рассрочника:", reply_markup=installer_menu())


# Выйти в главное меню
@lender_router.message(F.text == "🔙 Выйти в главное меню")
async def to_main_menu(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Выберите, кто вы:", reply_markup=main_menu())


# ➕ Добавить клиента
@lender_router.message(F.text == "➕ Добавить клиента")
async def add_client_start(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Введите ФИО клиента:", reply_markup=ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="◀️ Назад")]], resize_keyboard=True))
    await state.set_state(AddClient.full_name)


@lender_router.message(AddClient.full_name)
async def client_fullname(msg: Message, state: FSMContext):
    full_name = msg.text.strip()
    if len(full_name) < 5:
        return await msg.answer("⚠️ Введите корректное ФИО.")
    await state.update_data(full_name=full_name)
    await msg.answer("Введите серию и номер паспорта (10 цифр, без пробелов):")
    await state.set_state(AddClient.passport_number)


@lender_router.message(AddClient.passport_number)
async def client_passport(msg: Message, state: FSMContext):
    passport = msg.text.strip()
    if not (passport.isdigit() and len(passport) == 10):
        return await msg.answer("⚠️ Введите 10 цифр без пробелов.")
    await state.update_data(passport_number=passport)
    await msg.answer("Введите номер телефона клиента:")
    await state.set_state(AddClient.phone)


@lender_router.message(AddClient.phone)
async def client_phone(msg: Message, state: FSMContext):
    phone = ''.join(c for c in msg.text if c.isdigit())
    if phone.startswith("8"):
        phone = "7" + phone[1:]

    if len(phone) < 10:
        return await msg.answer("⚠️ Введите корректный номер (минимум 10 цифр).")

    await state.update_data(phone=phone)
    await msg.answer("Введите сумму рассрочки:")
    await state.set_state(AddClient.amount)


@lender_router.message(AddClient.amount)
async def client_amount(msg: Message, state: FSMContext):
    try:
        amount = float(msg.text)
        if amount <= 0:
            raise ValueError
    except ValueError:
        return await msg.answer("⚠️ Введите корректную сумму.")
    await state.update_data(amount=amount)
    await msg.answer("Введите срок рассрочки в месяцах (1–12):")
    await state.set_state(AddClient.months)


@lender_router.message(AddClient.months)
async def client_months(msg: Message, state: FSMContext):
    try:
        months = int(msg.text)
        if not 1 <= months <= 12:
            raise ValueError
    except ValueError:
        return await msg.answer("⚠️ Введите число от 1 до 12.")
    await state.update_data(months=months)
    await msg.answer("Введите название товара:")
    await state.set_state(AddClient.item_name)


@lender_router.message(AddClient.item_name)
async def client_item(msg: Message, state: FSMContext):
    await state.update_data(item_name=msg.text)
    await msg.answer("Сколько уже оплачено? (в ₽)")
    await state.set_state(AddClient.paid_so_far)


@lender_router.message(AddClient.paid_so_far)
async def client_paid_so_far(msg: Message, state: FSMContext):
    try:
        paid = float(msg.text)
    except ValueError:
        return await msg.answer("Введите сумму числом.")
    await state.update_data(paid_so_far=paid)
    await msg.answer("Введите дату следующего платежа (ДД.ММ.ГГГГ):")
    await state.set_state(AddClient.next_payment_date)


@lender_router.message(AddClient.next_payment_date)
async def client_finish(msg: Message, state: FSMContext):
    try:
        start_date = datetime.strptime(msg.text.strip(), "%d.%m.%Y").date()
    except ValueError:
        return await msg.answer("Неверный формат. Введите дату как ДД.ММ.ГГГГ.")

    await state.update_data(start_date=start_date)
    data = await state.get_data()

    required = ['full_name', 'passport_number', 'phone', 'amount', 'months', 'item_name', 'paid_so_far', 'start_date']
    missing = [k for k in required if k not in data or data[k] in [None, ""]]
    if missing:
        return await msg.answer(f"❌ Не все данные заполнены: {', '.join(missing)}")

    inst = await db.get_installer_by_telegram(msg.from_user.id)

    # 🔧 ZimmerFix: получить клиента с учётом рассрочника
    client = await db.get_client_by_phone_and_installer(data['phone'], inst['id'])
    if not client:
        await db.add_client(inst['id'], data['full_name'], data['phone'], passport_number=data['passport_number'])
        client = await db.get_client_by_phone_and_installer(data['phone'], inst['id'])

    rate = float(await db.get_installer_rate(inst['id'], data['months']))
    total = round(data['amount'] * (1 + rate / 100), 2)
    monthly = round((total - data['paid_so_far']) / data['months'], 2)

    await db.create_installment(
        client_id=client['id'],
        total_amount=total,
        months=data['months'],
        monthly_payment=monthly,
        item_name=data['item_name'],
        first_payment=data['paid_so_far'],
        start_date=start_date,
        item_price=data['amount']
    )

    # 🔒 Безопасная проверка баланса
    bal = await db.get_installer_balance(inst['id'])
    if not bal:
        await db.create_balance_if_not_exists(inst['id'])
        bal = await db.get_installer_balance(inst['id'])

    new_rot = float(bal['in_rotation'] or 0) + data['amount']
    await db.update_balance(inst['id'], in_rotation=new_rot)

    await msg.answer(
        f"✅ Клиент добавлен.\n📦 Сумма: {total} ₽\n📆 Срок: {data['months']} мес.\n"
        f"💸 Платёж/мес: {int(round(monthly))} ₽\n📅 Первый платёж: {start_date}",
        reply_markup=installer_menu()
    )
    await state.clear()


# 👥 Мои клиенты
@lender_router.message(F.text == "👥 Мои клиенты")
async def list_clients(msg: Message, state: FSMContext):
    await state.clear()
    inst = await db.get_installer_by_telegram(msg.from_user.id)
    clients = await db.get_clients_by_installer(inst['id'])

    has_output = False
    for c in clients:
        i = await db.get_installment_by_client_id(c['id'])
        if not i:
            continue
        payments = await db.get_payments_by_installment(i['id'])
        confirmed = [p for p in payments if p['is_confirmed']]
        if i['remaining_amount'] == 0:
            status = "✅ Клиент полностью оплатил рассрочку"
        else:
            next_due = i['start_date'] + relativedelta(months=len(confirmed))
            status = f"📅 Следующий платёж: {next_due}"

        total = Decimal(i['total_amount'] or 0)
        item = Decimal(i['item_price'] or 0)
        profit = max(Decimal(0), total - item)
        profit_int = int(profit.to_integral_value(rounding=ROUND_HALF_UP))

        await msg.answer(
            f"👤 {c['full_name']}\n📞 {c['phone_number']}\n"
            f"🛒 Товар: {i['item_name']}\n"
            f"💰 Остаток: {int(i['remaining_amount'])} ₽\n"
            f"📆 Срок: {i['months']} мес.\n"
            f"💸 Платёж/мес: {int(i['monthly_payment'])} ₽\n"
            f"📈 Твоя надбавка/выручка: {profit_int} ₽\n"
            f"{status}"
        )
        has_output = True

    if not has_output:
        await msg.answer("🕓 У вас пока нет клиентов с активной рассрочкой.")


# 🔛 Просроченные должники
@lender_router.message(F.text == "🔛 Просроченные должники")
async def overdue_clients(msg: Message, state: FSMContext):
    await state.clear()
    inst = await db.get_installer_by_telegram(msg.from_user.id)
    clients = await db.get_clients_by_installer(inst['id'])
    today = date.today()
    found = False
    for c in clients:
        i = await db.get_installment_by_client_id(c['id'])
        if not i:
            continue
        payments = await db.get_payments_by_installment(i['id'])
        confirmed = [p for p in payments if p['is_confirmed']]
        due = i['start_date'] + relativedelta(months=len(confirmed))
        if today > due:
            found = True
            delay = (today - due).days
            await msg.answer(
                f"📛 {c['full_name']}\n📞 {c['phone_number']}\n"
                f"💰 Остаток: {i['remaining_amount']} ₽\n"
                f"🕓 Просрочка: {delay} дней\n"
                f"📆 Срок: {i['months']} мес. | 💸 {i['monthly_payment']} ₽"
            )
    if not found:
        await msg.answer("✅ Просрочек нет.")


# ⚙️ Автонапоминание
@lender_router.message(F.text == "⚙️ Автонапоминание")
async def notify_toggle_menu(msg: Message, state: FSMContext):
    await state.clear()
    inst = await db.get_installer_by_telegram(msg.from_user.id)

    bal = await db.get_installer_balance(inst['id'])
    if not bal:
        await db.create_balance_if_not_exists(inst['id'])
        bal = await db.get_installer_balance(inst['id'])

    label = "✅ ВКЛЮЧЕНО" if bal['notify_enabled'] else "❌ ВЫКЛЮЧЕНО"

    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔁 Включить"), KeyboardButton(text="🔕 Отключить")],
            [KeyboardButton(text="◀️ Назад")]
        ],
        resize_keyboard=True
    )
    await state.set_state(AutoNotifyToggle.toggle)
    await msg.answer(f"Статус автонапоминаний: {label}", reply_markup=kb)


@lender_router.message(AutoNotifyToggle.toggle, F.text.in_(["🔁 Включить", "🔕 Отключить"]))
async def notify_toggle_action(msg: Message, state: FSMContext):
    enable = msg.text == "🔁 Включить"
    inst = await db.get_installer_by_telegram(msg.from_user.id)
    await db.toggle_notify(inst['id'], enable)
    await state.clear()
    await msg.answer(f"✅ Автонапоминания {'включены' if enable else 'отключены'}.", reply_markup=installer_menu())


@lender_router.message(AutoNotifyToggle.toggle, F.text == "◀️ Назад")
async def notify_back(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Меню рассрочника:", reply_markup=installer_menu())


# 📄 Напомнить об оплате
@lender_router.message(F.text == "📄 Напомнить об оплате")
async def remind_manual(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Введите номер клиента:", reply_markup=ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="◀️ Назад")]], resize_keyboard=True
    ))
    await state.set_state(ReminderState.wait_phone)


@lender_router.message(ReminderState.wait_phone, F.text == "◀️ Назад")
async def remind_back(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Меню рассрочника:", reply_markup=installer_menu())


@lender_router.message(ReminderState.wait_phone)
async def send_manual_reminder(msg: Message, state: FSMContext):
    phone = ''.join(c for c in msg.text if c.isdigit())
    if phone.startswith("8"):
        phone = "7" + phone[1:]

    client = await db.get_client_by_phone(phone)
    if client and client['telegram_id']:
        inst = await db.get_installment_by_client_id(client['id'])
        if not inst:
            return await msg.answer("У клиента нет активной рассрочки.", reply_markup=installer_menu())

        monthly = int(round(inst['monthly_payment']))
        await msg.bot.send_message(
            client['telegram_id'],
            f"🔔 Напоминаем! Пора внести платёж по рассрочке.\n💸 Сумма к оплате: {monthly} ₽"
        )
        await msg.answer("✅ Напоминание отправлено.", reply_markup=installer_menu())
    else:
        await msg.answer("Клиент не найден или не привязан к Telegram.", reply_markup=installer_menu())

    await state.clear()


# 📥 Фиксировать платеж вручную
@lender_router.message(F.text == "📥 Фиксировать платеж вручную")
async def fix_manual_payment_start(msg: Message, state: FSMContext):
    await state.clear()

    btn = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="◀️ Назад")]],
        resize_keyboard=True
    )

    await msg.answer("Введите номер клиента:", reply_markup=btn)
    await state.set_state(ConfirmCheck.entering_phone)


@lender_router.message(filters.StateFilter(ConfirmCheck.entering_phone))
async def fix_manual_payment_phone(msg: Message, state: FSMContext):
    phone = ''.join(c for c in msg.text if c.isdigit())
    if len(phone) < 10:
        return await msg.answer("Введите корректный номер (10+ цифр).")
    await state.update_data(phone=phone)
    await msg.answer("Введите ФИО клиента:")
    await state.set_state(ConfirmCheck.entering_full_name)


@lender_router.message(filters.StateFilter(ConfirmCheck.entering_full_name))
async def fix_manual_payment_name(msg: Message, state: FSMContext):
    full_name = msg.text.strip()
    data = await state.get_data()
    phone = data['phone']

    client = await db.get_client_by_phone(phone)
    if not client or client['full_name'].lower() != full_name.lower():
        return await msg.answer("Клиент не найден или ФИО не совпадает.")

    i = await db.get_installment_by_client_id(client['id'])
    if not i:
        return await msg.answer("У клиента нет активной рассрочки.")

    await state.update_data(installment_id=i['id'])
    await msg.answer("Введите сумму платежа:")
    await state.set_state(ConfirmCheck.entering_amount)


@lender_router.message(filters.StateFilter(ConfirmCheck.entering_amount))
async def fix_manual_payment_sum(msg: Message, state: FSMContext):
    try:
        amount = float(msg.text)
    except ValueError:
        return await msg.answer("Неверная сумма.")

    data = await state.get_data()
    inst = await db.get_installment_by_id(data['installment_id'])

    if not inst:
        return await msg.answer("Ошибка: рассрочка не найдена.")

    await db.add_payment(data['installment_id'], amount, is_confirmed=True)
    new_remaining = float(inst['remaining_amount']) - amount
    await db.update_installment_balance(data['installment_id'], new_remaining)

    await msg.answer("✅ Платёж зафиксирован.", reply_markup=installer_menu())
    await state.clear()


# 💰 Мой баланс
@lender_router.message(F.text == "💰 Мой баланс")
async def show_balance(msg: Message, state: FSMContext):
    await state.clear()
    inst = await db.get_installer_by_telegram(msg.from_user.id)
    bal = await db.get_installer_balance(inst['id'])
    if not bal:
        await db.create_balance_if_not_exists(inst['id'])
        bal = await db.get_installer_balance(inst['id'])

    in_hand = float(bal['in_hand'] or 0)
    in_rot = float(bal['in_rotation'] or 0)

    # 🔥 Выручка по сохранённому item_price
    clients = await db.get_clients_by_installer(inst['id'])
    total_profit = 0
    for c in clients:
        i = await db.get_installment_by_client_id(c['id'])
        if not i or i['remaining_amount'] == 0:
            continue
        total = float(i['total_amount'] or 0)
        item = float(i['item_price'] or 0)
        profit = int(round(max(0.0, total - item)))
        total_profit += profit

    await msg.answer(
        f"💼 В кармане: {int(in_hand)} ₽\n"
        f"🏦 В обороте: {int(in_rot)} ₽\n"
        f"📈 Ожидаемая выручка от оборота: {int(total_profit)} ₽",
        reply_markup=ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="➕ Пополнить"), KeyboardButton(text="➖ Списать")],
                [KeyboardButton(text="🔄 Изменить оборот"), KeyboardButton(text="◀️ Назад")]
            ],
            resize_keyboard=True
        )
    )
    await state.set_state(BalanceAdjust.topup_cash)


@lender_router.message(BalanceAdjust.topup_cash, F.text == "◀️ Назад")
@lender_router.message(BalanceAdjust.deduct_cash, F.text == "◀️ Назад")
@lender_router.message(BalanceAdjust.set_rotation, F.text == "◀️ Назад")
async def balance_back(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Меню рассрочника:", reply_markup=installer_menu())


@lender_router.message(BalanceAdjust.topup_cash)
async def balance_action_choose(msg: Message, state: FSMContext):
    if msg.text not in ["➕ Пополнить", "➖ Списать", "🔄 Изменить оборот"]:
        return await msg.answer("Выберите действие из кнопок.")
    await state.update_data(action=msg.text)
    await msg.answer("Введите сумму:")
    await state.set_state(BalanceAdjust.deduct_cash)


@lender_router.message(BalanceAdjust.deduct_cash)
async def balance_process(msg: Message, state: FSMContext):
    try:
        amount = float(msg.text)
    except ValueError:
        return await msg.answer("Введите корректную сумму.")
    data = await state.get_data()
    inst = await db.get_installer_by_telegram(msg.from_user.id)
    bal = await db.get_installer_balance(inst['id'])
    in_hand = float(bal['in_hand'] or 0)
    in_rot = float(bal['in_rotation'] or 0)

    if data['action'] == "➕ Пополнить":
        await db.update_balance(inst['id'], in_hand=in_hand + amount)
    elif data['action'] == "➖ Списать":
        await db.update_balance(inst['id'], in_hand=max(Decimal('0'), Decimal(in_hand) - Decimal(str(amount))))
    elif data['action'] == "🔄 Изменить оборот":
        await db.update_balance(inst['id'], in_rotation=amount)

    await msg.answer("✅ Баланс обновлён.", reply_markup=installer_menu())
    await state.clear()


# 📊 Рассчитать рассрочку (персональный)
@lender_router.message(F.text == "📊 Рассчитать рассрочку")
async def calc_start(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Введите сумму товара:", reply_markup=ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="◀️ Назад")]], resize_keyboard=True))
    await state.set_state(LenderCalcState.waiting_for_amount)


@lender_router.message(LenderCalcState.waiting_for_amount, F.text == "◀️ Назад")
@lender_router.message(LenderCalcState.waiting_for_months, F.text == "◀️ Назад")
@lender_router.message(LenderCalcState.wait_option_after_calc, F.text == "◀️ Назад")
@lender_router.message(LenderCalcState.custom_first_payment, F.text == "◀️ Назад")
async def back_from_calc(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Меню рассрочника:", reply_markup=installer_menu())


@lender_router.message(LenderCalcState.waiting_for_amount)
async def calc_amount(msg: Message, state: FSMContext):
    try:
        amount = float(msg.text)
        if amount <= 0:
            raise ValueError
    except ValueError:
        return await msg.answer("⚠️ Введите корректную сумму.")
    await state.update_data(amount=amount)
    await msg.answer("Введите срок рассрочки в месяцах (1–12):")
    await state.set_state(LenderCalcState.waiting_for_months)


@lender_router.message(LenderCalcState.waiting_for_months)
async def calc_months(msg: Message, state: FSMContext):
    try:
        months = int(msg.text)
        if not 1 <= months <= 12:
            raise ValueError
    except ValueError:
        return await msg.answer("⚠️ Введите число от 1 до 12.")
    data = await state.get_data()
    amount = data['amount']
    inst = await db.get_installer_by_telegram(msg.from_user.id)
    rate = float(await db.get_installer_rate(inst['id'], months))
    total = round(amount * (1 + rate / 100), 2)
    first = round(total * 0.3, 2)
    monthly = round((total - first) / months, 2)
    await state.update_data(months=months, total=total, monthly=monthly)
    await msg.answer(
        f"💳 30% взнос:\nСумма: {total} ₽\nВзнос: {first} ₽\nОстаток: {total - first} ₽\nПлатёж/мес: {monthly} ₽")
    await msg.answer(f"💳 Без взноса:\nПлатёж/мес: {round(total / months, 2)} ₽")
    await msg.answer("Хотите ввести свою сумму взноса?", reply_markup=ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Своим взносом"), KeyboardButton(text="◀️ Назад")]],
        resize_keyboard=True
    ))
    await state.set_state(LenderCalcState.wait_option_after_calc)


@lender_router.message(LenderCalcState.wait_option_after_calc, F.text == "Своим взносом")
async def custom_down_prompt(msg: Message, state: FSMContext):
    await msg.answer("Введите сумму первого взноса:")
    await state.set_state(LenderCalcState.custom_first_payment)


@lender_router.message(LenderCalcState.custom_first_payment)
async def custom_calc(msg: Message, state: FSMContext):
    try:
        custom = float(msg.text)
    except ValueError:
        return await msg.answer("⚠️ Введите корректную сумму.")
    data = await state.get_data()
    total = data['total']
    months = data['months']
    if custom >= total:
        return await msg.answer("Первый взнос не может быть больше суммы.")
    left = round(total - custom, 2)
    monthly = round(left / months, 2)
    await msg.answer(f"💳 Взнос: {custom} ₽\nОстаток: {left} ₽\nПлатёж/мес: {monthly} ₽",
                     reply_markup=installer_menu())
    await state.clear()


# 🔍 Проверить клиента
@lender_router.message(F.text == "🔍 Проверить клиента")
async def check_start(msg: Message, state: FSMContext):
    await state.clear()

    btn = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="◀️ Назад")]],
        resize_keyboard=True
    )

    await msg.answer("Введите ФИО клиента:", reply_markup=btn)
    await state.set_state(CheckClient.full_name)


@lender_router.message(CheckClient.full_name)
async def check_name(msg: Message, state: FSMContext):
    await state.update_data(full_name=msg.text.strip())
    await msg.answer("Введите серию и номер паспорта (10 цифр, без пробелов):")
    await state.set_state(CheckClient.passport_number)


@lender_router.message(CheckClient.passport_number)
async def check_passport(msg: Message, state: FSMContext):
    passport = msg.text.strip()
    if not (passport.isdigit() and len(passport) == 10):
        return await msg.answer("Введите 10 цифр без пробелов.")

    data = await state.get_data()
    results = await db.find_clients_by_name_passport(data['full_name'], passport)

    if not results:
        await msg.answer("Клиент не найден.")
    else:
        for c in results:
            installments = await db.get_all_installments_by_client_id(c['id'])
            active = [i for i in installments if i['remaining_amount'] > 0]

            status = "✅ Рассрочка есть" if active else "⏳ Рассрочек нет"

            installer = await db.get_installer_by_id(c['installer_id'])
            installer_name = installer['full_name'] if installer else "Не найден"

            text = (
                f"👤 {c['full_name']}\n"
                f"📞 {c['phone_number']}\n"
                f"🪪 Паспорт: {passport}\n"
                f"Статус: {status}\n"
                f"👷 Кто выдал: {installer_name}"
            )

            # Добавить информацию по каждой активной рассрочке
            for i in active:
                text += (
                    f"\n\n📦 Сумма: {int(i['total_amount'])} ₽"
                    f"\n💳 Остаток: {int(i['remaining_amount'])} ₽"
                    f"\n📆 Срок: {i['months']} мес."
                    f"\n💸 Платёж/мес: {int(i['monthly_payment'])} ₽"
                )

            await msg.answer(text)

    await state.clear()


# 🛒 Заказать товар
@lender_router.message(F.text == "🛒 Заказать товар")
async def order_start(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Введите цену товара:", reply_markup=ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="◀️ Назад")]], resize_keyboard=True))
    await state.set_state(OrderItem.waiting_price)


@lender_router.message(OrderItem.waiting_price, F.text == "◀️ Назад")
async def order_cancel_step1(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Меню рассрочника:", reply_markup=installer_menu())


@lender_router.message(OrderItem.waiting_price)
async def order_get_price(msg: Message, state: FSMContext):
    try:
        price = float(msg.text)
        if price <= 0:
            raise ValueError
    except ValueError:
        return await msg.answer("Введите корректную сумму.")

    await state.update_data(price=price)
    await msg.answer("Введите срок рассрочки в месяцах (1–12):")
    await state.set_state(OrderItem.waiting_months)


@lender_router.message(OrderItem.waiting_months, F.text == "◀️ Назад")
async def order_cancel_step2(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Меню рассрочника:", reply_markup=installer_menu())


@lender_router.message(OrderItem.waiting_months)
async def order_calc(msg: Message, state: FSMContext):
    try:
        months = int(msg.text)
        if not 1 <= months <= 12:
            raise ValueError
    except ValueError:
        return await msg.answer("Введите число от 1 до 12.")

    data = await state.get_data()
    price = data['price']

    inst = await db.get_installer_by_telegram(msg.from_user.id)
    bal = await db.get_installer_balance(inst['id'])
    if not bal:
        await db.create_balance_if_not_exists(inst['id'])
        bal = await db.get_installer_balance(inst['id'])

    in_hand = float(bal['in_hand'] or 0)

    if in_hand >= price:
        await state.clear()
        return await msg.answer(f"✅ У вас достаточно средств: {int(in_hand)} ₽ ≥ {int(price)} ₽",
                                reply_markup=installer_menu())

    rate = float(await db.get_installer_rate(inst['id'], months))
    total = round(price * (1 + rate / 100), 2)
    first = round(price - in_hand, 2)
    remaining = round(total - first, 2)
    monthly = round(remaining / months, 2)

    await msg.answer(
        f"🛒 Стоимость товара: {int(price)} ₽\n"
        f"💵 Ваши средства: {int(in_hand)} ₽\n"
        f"💰 Первый взнос: {int(first)} ₽\n"
        f"📈 Ваша ставка: {rate}%\n"
        f"💳 Общая сумма по рассрочке: {int(total)} ₽\n"
        f"Остаётся в рассрочку: {int(remaining)} ₽\n"
        f"📆 Срок: {months} мес.\n"
        f"💸 Ежемесячный платёж: {int(monthly)} ₽",
        reply_markup=installer_menu()
    )
    await state.clear()


# 💰 Платежи через 3 дня
@lender_router.message(F.text == "💰 Платежи через 3 дня")
async def show_upcoming_payments(msg: Message, state: FSMContext):
    await state.clear()
    inst = await db.get_installer_by_telegram(msg.from_user.id)
    clients = await db.get_clients_by_installer(inst['id'])
    today = date.today()
    found = False

    for c in clients:
        i = await db.get_installment_by_client_id(c['id'])
        if not i or i['remaining_amount'] <= 0:
            continue

        payments = await db.get_payments_by_installment(i['id'])
        confirmed = [p for p in payments if p['is_confirmed']]
        next_due = i['start_date'] + relativedelta(months=len(confirmed))
        days_left = (next_due - today).days

        if 0 <= days_left <= 3:
            found = True
            await msg.answer(
                f"👤 {c['full_name']}\n"
                f"📞 {c['phone_number']}\n"
                f"💰 Остаток: {int(i['remaining_amount'])} ₽\n"
                f"📅 Следующий платёж: {next_due} (через {days_left} дн.)\n"
                f"💸 Платёж/мес: {int(i['monthly_payment'])} ₽"
            )

    if not found:
        await msg.answer("✅ В ближайшие 3 дня платежей нет.")


# 📊 Моя надбавка %
@lender_router.message(F.text == "📊 Моя надбавка %")
async def rate_menu(msg: Message, state: FSMContext):
    await state.clear()
    inst = await db.get_installer_by_telegram(msg.from_user.id)
    text = "📊 Текущие ставки рассрочки:\n"
    for m in range(1, 13):
        rate = await db.get_installer_rate(inst['id'], m)
        text += f"{m} мес: {rate}%\n"
    text += "\nВведите срок (в месяцах), чтобы изменить ставку:"
    await msg.answer(text, reply_markup=ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="◀️ Назад")]], resize_keyboard=True))
    await state.set_state(UpdateRate.waiting_for_month)


@lender_router.message(UpdateRate.waiting_for_month, F.text == "◀️ Назад")
@lender_router.message(UpdateRate.waiting_for_percent, F.text == "◀️ Назад")
async def rate_back(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Меню рассрочника:", reply_markup=installer_menu())


@lender_router.message(UpdateRate.waiting_for_month)
async def rate_update(msg: Message, state: FSMContext):
    try:
        months = int(msg.text)
        if not 1 <= months <= 12:
            raise ValueError
    except ValueError:
        return await msg.answer("Введите число от 1 до 12.")
    await state.update_data(months=months)
    await msg.answer(f"Введите процент для {months} мес:")
    await state.set_state(UpdateRate.waiting_for_percent)


@lender_router.message(UpdateRate.waiting_for_percent)
async def rate_percent(msg: Message, state: FSMContext):
    try:
        percent = float(msg.text)
    except ValueError:
        return await msg.answer("Введите число (например, 12.5)")
    data = await state.get_data()
    inst = await db.get_installer_by_telegram(msg.from_user.id)
    await db.set_installer_rate(inst['id'], data['months'], percent)
    await msg.answer(f"✅ Ставка для {data['months']} мес. установлена: {percent}%", reply_markup=installer_menu())
    await state.clear()


# ✅ Чеки, ожидающие подтверждения
@lender_router.message(F.text == "✅ Чеки, ожидающие подтверждения")
async def check_unconfirmed(msg: Message, state: FSMContext):
    await state.clear()
    inst = await db.get_installer_by_telegram(msg.from_user.id)
    clients = await db.get_clients_by_installer(inst['id'])
    found = False

    for c in clients:
        i = await db.get_installment_by_client_id(c['id'])
        if not i:
            continue
        payments = await db.get_payments_by_installment(i['id'])
        for p in payments:
            if not p['is_confirmed'] and p['proof']:
                markup = InlineKeyboardMarkup(inline_keyboard=[[
                    InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"confirm_{p['id']}_{i['id']}"),
                    InlineKeyboardButton(text="❌ Удалить", callback_data=f"delete_{p['id']}")
                ]])
                found = True
                if p['proof'].startswith("AgAC"):
                    await msg.answer_photo(
                        p['proof'],
                        caption=f"💳 Чек #{p['id']} от {c['full_name']}",
                        reply_markup=markup
                    )
                else:
                    await msg.answer_document(
                        p['proof'],
                        caption=f"💳 Чек #{p['id']} от {c['full_name']}",
                        reply_markup=markup
                    )

    if not found:
        await msg.answer("🕓 Нет чеков, ожидающих подтверждения.")


# ✅ Подтвердить чек → FSM: ввод суммы
@lender_router.callback_query(F.data.startswith("confirm_"))
async def confirm_prompt(cb: CallbackQuery, state: FSMContext):
    _, pid, iid = cb.data.split("_")
    pid, iid = int(pid), int(iid)

    await state.update_data(payment_id=pid, installment_id=iid)
    await cb.message.answer("Введите сумму платежа клиента (в ₽):")
    await state.set_state(PaymentConfirm.entering_amount)
    await cb.answer()


# FSM: получаем сумму → подтверждаем чек, обновляем баланс
@lender_router.message(filters.StateFilter(PaymentConfirm.entering_amount))
async def confirm_with_amount(msg: Message, state: FSMContext):
    try:
        amount = float(msg.text.replace(",", "."))
    except ValueError:
        return await msg.answer("⚠️ Введите корректную сумму.")

    data = await state.get_data()
    pid = int(data['payment_id'])
    iid = int(data['installment_id'])

    inst = await db.get_installment_by_id(iid)
    if not inst:
        return await msg.answer("Ошибка: рассрочка не найдена.")

    await db.confirm_payment(pid)
    await db.set_payment_amount(pid, amount)
    new_remaining = float(inst['remaining_amount']) - amount
    await db.update_installment_balance(iid, new_remaining)

    await msg.answer(f"✅ Чек #{pid} подтверждён. Сумма: {int(amount)} ₽ списана.", reply_markup=installer_menu())
    await state.clear()


# ❌ Удалить чек
@lender_router.callback_query(F.data.startswith("delete_"))
async def delete_check(cb: CallbackQuery):
    pid = int(cb.data.split("_")[1])
    await db.delete_payment(pid)
    await cb.message.edit_caption("❌ Чек удалён")
    await cb.answer("Удалено")