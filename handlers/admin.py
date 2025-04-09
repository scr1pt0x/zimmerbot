from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from aiogram.filters import StateFilter
from keyboards import admin_menu, installer_menu, main_menu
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