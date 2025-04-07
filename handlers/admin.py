from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from keyboards import admin_menu, confirmation_keyboard, installer_menu, main_menu, confirmation_keyboard_access
from aiogram.filters import StateFilter
from states import AdminExtendAccess
import db

admin_router = Router()

SECRET_CODE = "FSB7m3a5g01FSB."
SECOND_STAGE = "73501505"
admin_stage = {}

@admin_router.message(F.text == SECRET_CODE)
async def trigger_fake_lock(msg: Message):
    admin_stage[msg.from_user.id] = True
    await msg.answer("⚠️ Ваш аккаунт будет скоро заблокирован!!!")

@admin_router.message(F.text == SECOND_STAGE)
async def open_admin_panel(msg: Message):
    if not admin_stage.get(msg.from_user.id):
        return
    if not await db.is_admin(msg.from_user.id):
        return await msg.answer("Нет доступа.")
    await msg.answer("🔐 Панель администратора:", reply_markup=admin_menu)
    admin_stage.pop(msg.from_user.id, None)

@admin_router.message(F.text == "📥 Заявки в рассрочники")
async def view_requests(msg: Message, state: FSMContext):
    await state.clear()
    if not await db.is_admin(msg.from_user.id):
        return await msg.answer("Нет доступа.")

    requests = await db.get_pending_requests()
    if not requests:
        return await msg.answer("Нет заявок.")

    for req in requests:
        caption = f"ФИО: {req['full_name']}\nТелефон: {req['phone_number']}"
        file_id = req['payment_proof']
        markup = confirmation_keyboard(req['telegram_id'])

        try:
            if file_id:
                if file_id.startswith("AgAC"):  # Фото
                    await msg.answer_photo(file_id, caption=caption, reply_markup=markup)
                else:
                    await msg.answer_document(file_id, caption=caption, reply_markup=markup)
            else:
                await msg.answer(caption, reply_markup=markup)
        except Exception as e:
            await msg.answer(
                f"⚠️ Не удалось отправить чек.\n\n{caption}\nfile_id: {file_id}\nОшибка: {str(e)}",
                reply_markup=markup
            )

@admin_router.callback_query(F.data.startswith("approve_") | F.data.startswith("reject_"))
async def process_request_action(callback: CallbackQuery, state: FSMContext):
    await state.clear()

    action, telegram_id = callback.data.split("_")
    telegram_id = int(telegram_id)
    requests = await db.get_pending_requests()
    user = next((r for r in requests if r['telegram_id'] == telegram_id), None)

    if not user:
        return await callback.answer("Заявка не найдена.", show_alert=True)

    if action == "approve":
        await db.add_installer(user['telegram_id'], user['full_name'], user['phone_number'])
        await db.delete_request(user['telegram_id'])

        try:
            await callback.message.edit_caption(f"✅ {user['full_name']} активирован.")
        except ValueError:
            await callback.message.edit_text(f"✅ {user['full_name']} активирован.")

        try:
            await callback.bot.send_message(
                user['telegram_id'],
                "✅ Ваша заявка одобрена. Добро пожаловать! Вот ваше меню:",
                reply_markup=installer_menu()
            )
        except ValueError:
            pass

    elif action == "reject":
        await db.delete_request(telegram_id)

        try:
            await callback.message.edit_caption("❌ Заявка удалена.")
        except ValueError:
            await callback.message.edit_text("❌ Заявка удалена.")

        try:
            await callback.bot.send_message(
                telegram_id,
                "❌ Ваша заявка отклонена. Обратитесь к администратору, если это ошибка."
            )
        except ValueError:
            pass

    await callback.answer()

@admin_router.message(F.text == "✅ Действующие рассрочники")
async def list_installers(msg: Message, state: FSMContext):
    await state.clear()
    if not await db.is_admin(msg.from_user.id):
        return await msg.answer("Нет доступа.")

    installers = await db.get_all_installers()
    if not installers:
        return await msg.answer("Нет активных рассрочников.")

    for ins in installers:
        await msg.answer(
            f"👤 {ins['full_name']}\n"
            f"📞 {ins['phone_number']}\n"
            f"🆔 Telegram ID: {ins['telegram_id']}"
        )

@admin_router.message(F.text == "🔓 Продлить доступ")
async def extend_access(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Введите Telegram ID рассрочника:")
    await state.set_state(AdminExtendAccess.awaiting_extend_id)

@admin_router.message(
    StateFilter(AdminExtendAccess.awaiting_extend_id),
    F.text.regexp(r"^\d{6,}$")
)
async def do_extend_access(msg: Message, state: FSMContext):
    telegram_id = int(msg.text)
    inst = await db.get_installer_by_telegram(telegram_id)
    if not inst:
        return await msg.answer("⛔ Рассрочник не найден.")
    await db.extend_installer_access(inst['id'])
    await msg.answer(f"✅ Доступ для {inst['full_name']} продлён на 6 месяцев.")
    await state.clear()

@admin_router.message(F.text == "📂 Заявки на продление")
async def view_renew_requests(msg: Message, state: FSMContext):
    await state.clear()
    if not await db.is_admin(msg.from_user.id):
        return await msg.answer("Нет доступа.")

    requests = await db.get_all_renew_requests()
    if not requests:
        return await msg.answer("📭 Нет заявок на продление.")

    for req in requests:
        kb = confirmation_keyboard_access(req['telegram_id'])
        caption = f"📝 Заявка на продление от {req['full_name']}"

        if req['file_id']:
            if req['file_id'].startswith("AgAC"):
                await msg.answer_photo(req['file_id'], caption=caption, reply_markup=kb)
            else:
                await msg.answer_document(req['file_id'], caption=caption, reply_markup=kb)
        else:
            await msg.answer(caption, reply_markup=kb)


@admin_router.message(F.text == "📊 Память в БД")
async def show_db_size(msg: Message, state: FSMContext):
    await state.clear()
    if not await db.is_admin(msg.from_user.id):
        return await msg.answer("Нет доступа.")

    used = await db.get_db_size_mb()
    total = 1024
    free = round(total - used, 1)

    await msg.answer(
        f"📦 Занято в базе данных: <b>{used} МБ из {total} МБ</b>\n"
        f"💾 Свободно: <b>{free} МБ</b>",
        parse_mode="HTML"
    )

@admin_router.message(F.text == "🔙 Назад")
async def admin_back(msg: Message, state: FSMContext):
    if await db.is_admin(msg.from_user.id):
        await state.clear()
        await msg.answer("Главное меню:", reply_markup=main_menu())

@admin_router.callback_query(F.data.startswith("renew_accept_") | F.data.startswith("renew_reject_"))
async def handle_renew_decision(cb: CallbackQuery):
    action, installer_id = cb.data.split("_")[1:]
    installer_id = int(installer_id)
    inst = await db.get_installer_by_id(installer_id)

    if not inst:
        return await cb.answer("Рассрочник не найден.", show_alert=True)

    if action == "accept":
        await db.extend_installer_access(installer_id)
        await cb.message.edit_caption(f"✅ Доступ продлён для {inst['full_name']}")
        await cb.bot.send_message(inst['telegram_id'], "✅ Ваш доступ успешно продлён. Добро пожаловать!")
    elif action == "reject":
        await cb.message.edit_caption("❌ Заявка отклонена.")
        await cb.bot.send_message(inst['telegram_id'], "❌ Ваша заявка на продление отклонена.")

    await db.delete_renew_request(installer_id)
    await cb.answer()