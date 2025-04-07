import asyncio
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta
from db import (
    get_all_installers, get_clients_by_installer,
    get_installment_by_client_id, get_payments_by_installment,
    get_notify_status, get_installer_by_id, get_admin_ids
)

async def send_reminders(bot):
    today = date.today()
    installers = await get_all_installers()

    for ins in installers:
        if not await get_notify_status(ins['id']):
            continue

        clients = await get_clients_by_installer(ins['id'])

        for client in clients:
            if not client['telegram_id']:
                continue

            inst = await get_installment_by_client_id(client['id'])
            if not inst:
                continue

            payments = await get_payments_by_installment(inst['id'])
            paid_months = len([p for p in payments if p['is_confirmed']])
            if paid_months >= inst['months']:
                continue

            next_due_date = inst['start_date'] + relativedelta(months=paid_months)
            days_left = (next_due_date - today).days

            monthly_payment = int(round(inst['monthly_payment']))

            try:
                if 0 <= days_left <= 3:
                    await bot.send_message(
                        client['telegram_id'],
                        f"🔔 Напоминаем! Через {days_left} дн. платёж по рассрочке.\nСумма: {monthly_payment} ₽"
                    )
                elif days_left < 0:
                    await bot.send_message(
                        client['telegram_id'],
                        f"❗ У вас просрочка: {abs(days_left)} дн.\nСумма: {monthly_payment} ₽. Срочно оплатите!"
                    )
                    installer = await get_installer_by_id(ins['id'])
                    if installer and installer['telegram_id']:
                        await bot.send_message(
                            installer['telegram_id'],
                            f"⚠️ У клиента {client['full_name']} просрочка {abs(days_left)} дн."
                        )
            except Exception as e:
                print(f"[auto_notify error] {client['full_name']}: {e}")
                continue

# 🔔 Уведомление об окончании доступа к кабинету
async def send_expiring_access_notifications(bot):
    today = date.today()
    warning_day = today + timedelta(days=7)
    installers = await get_all_installers()
    admin_ids = await get_admin_ids()

    for inst in installers:
        if not inst['access_until']:
            continue

        if inst['access_until'] == warning_day:
            # Уведомление рассрочнику
            if inst['telegram_id']:
                await bot.send_message(
                    inst['telegram_id'],
                    f"⏳ Ваш доступ к кабинету истекает {inst['access_until']}. Обратитесь к администратору для продления."
                )

            # Уведомление администраторам
            for admin_id in admin_ids:
                await bot.send_message(
                    admin_id,
                    f"⚠️ У рассрочника {inst['full_name']} (ID {inst['telegram_id']}) доступ истекает {inst['access_until']}"
                )

async def reminder_loop(bot):
    while True:
        try:
            await send_reminders(bot)
            await send_expiring_access_notifications(bot)
        except Exception as e:
            print("[reminder_loop error]", e)
        await asyncio.sleep(86400)  # 1 раз в сутки