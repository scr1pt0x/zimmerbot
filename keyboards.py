from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

# Главное меню
def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Я клиент"), KeyboardButton(text="Я рассрочник")],
            [KeyboardButton(text="📈 Рассчитать рассрочку")],
            [KeyboardButton(text="ℹ️ О проекте")],
        ],
        resize_keyboard=True
    )

#Пункты в главном меню
project_info_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🛡 Политика безопасности")],
        [KeyboardButton(text="🔒 Политика конфиденциальности")],
        [KeyboardButton(text="📃 Условия предоставления сервиса")],
        [KeyboardButton(text="⚠️ Отказ от ответственности")],
        [KeyboardButton(text="ℹ️ О боте")],
        [KeyboardButton(text="🔙 Назад")]
    ],
    resize_keyboard=True
)

# Меню клиента
def client_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Сколько я должен?"), KeyboardButton(text="💸 История платежей")],
            [KeyboardButton(text="📤 Отправить чек"), KeyboardButton(text="📈 Рассчитать рассрочку")],
            [KeyboardButton(text="🔙 Назад")]
        ],
        resize_keyboard=True
    )


# Меню рассрочника
def installer_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Добавить клиента"), KeyboardButton(text="👥 Мои клиенты")],
            [KeyboardButton(text="📄 Напомнить об оплате"), KeyboardButton(text="📥 Фиксировать платеж вручную")],
            [KeyboardButton(text="✅ Чеки, ожидающие подтверждения"), KeyboardButton(text="💰 Мой баланс")],
            [KeyboardButton(text="📊 Рассчитать рассрочку"), KeyboardButton(text="📊 Моя надбавка %")],
            [KeyboardButton(text="🔛 Просроченные должники"), KeyboardButton(text="⚙️ Автонапоминание")],
            [KeyboardButton(text="🔍 Проверить клиента"), KeyboardButton(text="🛒 Заказать товар")],
            [KeyboardButton(text="💰 Платежи через 3 дня")], [KeyboardButton(text="🔙 Выйти в главное меню")]
        ],
        resize_keyboard=True
    )

# Отправка номера
send_phone_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📱 Отправить номер", request_contact=True)],
        [KeyboardButton(text="🧪 Я тестер ЮKassa (клиент)")],
        [KeyboardButton(text="🔙 Назад")]
    ],
    resize_keyboard=True,
    one_time_keyboard=True
)

# Клавиатура для тестеров ЮKassa (после регистрации)
tester_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🧪 Я тестер ЮKassa (рассрочник)")]
    ],
    resize_keyboard=True
)


# Меню админа
admin_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="✅ Действующие рассрочники")],
        [KeyboardButton(text="🔓 Продлить доступ")],
        [KeyboardButton(text="📊 Память в БД")],
        [KeyboardButton(text="🔙 Назад")]
    ],
    resize_keyboard=True
)

# Inline подтверждение заявки
# def confirmation_keyboard(telegram_id: int) -> InlineKeyboardMarkup:
#     return InlineKeyboardMarkup(
#         inline_keyboard=[
#             [
#                 InlineKeyboardButton(text="✅ Активировать", callback_data=f"approve_{telegram_id}"),
#                 InlineKeyboardButton(text="❌ Удалить", callback_data=f"reject_{telegram_id}")
#             ]
#         ]
#     )

# def confirmation_keyboard_access(installer_id: int) -> InlineKeyboardMarkup:
#     return InlineKeyboardMarkup(
#         inline_keyboard=[
#             [
#                 InlineKeyboardButton(text="✅ Продлить", callback_data=f"renew_accept_{installer_id}"),
#                 InlineKeyboardButton(text="❌ Отклонить", callback_data=f"renew_reject_{installer_id}")
#             ]
#         ]
#     )