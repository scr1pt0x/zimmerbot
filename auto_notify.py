import asyncio
from datetime import date
from dateutil.relativedelta import relativedelta
from db import (
    get_all_installers, get_clients_by_installer,
    get_installment_by_client_id, get_payments_by_installment,
    get_notify_status, get_installer_by_id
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
                continue  # Пропустить если не привязан к Telegram

            inst = await get_installment_by_client_id(client['id'])
            if not inst:
                continue

            payments = await get_payments_by_installment(inst['id'])
            paid_months = len([p for p in payments if p['is_confirmed']])
            if paid_months >= inst['months']:
                continue

            # ← безопасный расчёт даты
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

async def reminder_loop(bot):
    while True:
        try:
            await send_reminders(bot)
        except Exception as e:
            print("[reminder_loop error]", e)
        await asyncio.sleep(86400)  # Раз в сутки