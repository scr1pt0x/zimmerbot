from aiogram.fsm.state import State, StatesGroup

class InstallerRegistration(StatesGroup):
    waiting_for_full_name = State()
    waiting_for_phone_number = State()
    waiting_for_payment_proof = State()

class ClientState(StatesGroup):
    verified = State()

class AddClient(StatesGroup):
    full_name = State()
    passport_number = State()
    phone = State()
    amount = State()
    months = State()
    item_name = State()
    paid_so_far = State()
    next_payment_date = State()

class BalanceAdjust(StatesGroup):
    topup_cash = State()
    deduct_cash = State()
    set_rotation = State()

class ReminderState(StatesGroup):
    wait_phone = State()

class ClientCalcState(StatesGroup):
    waiting_for_amount = State()
    waiting_for_months = State()
    wait_option_after_calc = State()
    custom_first_payment = State()

class LenderCalcState(StatesGroup):
    waiting_for_amount = State()
    waiting_for_months = State()
    wait_option_after_calc = State()
    custom_first_payment = State()

class UpdateRate(StatesGroup):
    waiting_for_month = State()
    waiting_for_percent = State()

class CheckClient(StatesGroup):
    full_name = State()
    passport_number = State()

class OrderItem(StatesGroup):
    waiting_price = State()
    waiting_months = State()

class ConfirmCheck(StatesGroup):
    entering_phone = State()
    entering_full_name = State()
    entering_amount = State()

class AutoNotifyToggle(StatesGroup):
    toggle = State()

class PaymentConfirm(StatesGroup):
    entering_amount = State()

class AdminExtendAccess(StatesGroup):
    awaiting_extend_id = State()

class InstallerAccessRenewal(StatesGroup):
    waiting_for_proof = State()
