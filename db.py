from typing import Optional
import asyncpg
import ssl
from config import DB_CONFIG

pool: Optional[asyncpg.Pool] = None

async def init_db():
    global pool
    ssl_context = ssl.create_default_context()
    pool = await asyncpg.create_pool(
        **DB_CONFIG,
        ssl=ssl_context,
        max_inactive_connection_lifetime=60  # или 30 сек
    )

# --- Админ ---
async def is_admin(telegram_id):
    async with pool.acquire() as conn:
        return await conn.fetchval("SELECT 1 FROM admins WHERE telegram_id = $1", telegram_id)

async def get_admin_ids():
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT telegram_id FROM admins")
        return [r['telegram_id'] for r in rows]

# --- Рассрочники ---
async def add_installer(telegram_id, full_name, phone_number, trial_days: int = 180):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO installers (telegram_id, full_name, phone_number, is_active, access_until)
            VALUES ($1, $2, $3, TRUE, CURRENT_DATE + $4 * INTERVAL '1 day')
        """, telegram_id, full_name, phone_number, trial_days)

async def get_installer_by_telegram(telegram_id):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM installers WHERE telegram_id = $1", telegram_id)

async def get_installer_by_id(installer_id):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM installers WHERE id = $1", installer_id)

async def get_all_installers():
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM installers WHERE is_active = TRUE")

async def delete_installer(telegram_id):
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM installers WHERE telegram_id = $1", telegram_id)

# --- Заявки ---
async def add_installer_request(telegram_id, full_name, phone_number):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO installer_requests (telegram_id, full_name, phone_number)
            VALUES ($1, $2, $3)
        """, telegram_id, full_name, phone_number)

async def attach_payment_proof(telegram_id, file_id):
    async with pool.acquire() as conn:
        await conn.execute("UPDATE installer_requests SET payment_proof = $1 WHERE telegram_id = $2", file_id, telegram_id)

async def get_pending_requests():
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM installer_requests")

async def delete_request(telegram_id):
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM installer_requests WHERE telegram_id = $1", telegram_id)

# --- Клиенты ---
async def add_client(installer_id, full_name, phone_number, telegram_id=None, passport_number=None):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO clients (installer_id, full_name, phone_number, telegram_id, passport_number)
            VALUES ($1, $2, $3, $4, $5)
        """, installer_id, full_name, phone_number, telegram_id, passport_number)

async def get_client_by_phone(phone_number):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM clients WHERE phone_number = $1", phone_number)


async def get_clients_by_phone(phone_number):
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM clients WHERE phone_number = $1", phone_number)


async def get_client_by_telegram(telegram_id):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM clients WHERE telegram_id = $1", telegram_id)

async def get_clients_by_installer(installer_id):
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM clients WHERE installer_id = $1", installer_id)

async def update_client_telegram(phone_number, telegram_id, installer_id):
    async with pool.acquire() as conn:
        await conn.execute("""
            UPDATE clients
            SET telegram_id = $1
            WHERE phone_number = $2 AND installer_id = $3 AND telegram_id IS NULL
        """, telegram_id, phone_number, installer_id)


# --- Рассрочки ---
async def create_installment(client_id, total_amount, months, monthly_payment, item_name=None, first_payment=0, start_date=None, item_price=0):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO installments (
                client_id,
                total_amount,
                item_price,
                months,
                monthly_payment,
                first_payment,
                remaining_amount,
                start_date,
                item_name
            )
            VALUES (
                $1, $2::NUMERIC, $8::NUMERIC, $3::INTEGER, $4::NUMERIC,
                $5::NUMERIC, ($2::NUMERIC - $5::NUMERIC), $6::DATE, $7
            )
        """, client_id, total_amount, months, monthly_payment, first_payment, start_date, item_name, item_price)

async def get_installment_by_client_id(client_id):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM installments WHERE client_id = $1 ORDER BY id DESC LIMIT 1", client_id)

async def update_installment_balance(installment_id, new_balance):
    async with pool.acquire() as conn:
        await conn.execute("UPDATE installments SET remaining_amount = $1 WHERE id = $2", new_balance, installment_id)

async def mark_installment_as_paid(installment_id):
    async with pool.acquire() as conn:
        await conn.execute("UPDATE installments SET remaining_amount = 0 WHERE id = $1", installment_id)

# --- Платежи ---
async def add_payment(installment_id, amount, is_confirmed=True, proof=None):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO payments (installment_id, amount, is_confirmed, proof, paid_at)
            VALUES ($1, $2, $3, $4, CURRENT_DATE)
        """, installment_id, amount, is_confirmed, proof)

async def get_payments_by_installment(installment_id):
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM payments WHERE installment_id = $1 ORDER BY paid_at", installment_id)

async def get_unconfirmed_payments():
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM payments WHERE is_confirmed = FALSE AND proof IS NOT NULL")

async def confirm_payment(payment_id):
    async with pool.acquire() as conn:
        await conn.execute("UPDATE payments SET is_confirmed = TRUE WHERE id = $1", payment_id)

# 📦 Удалить платёж по ID
async def delete_payment(payment_id: int):
    async with pool.acquire() as conn:
        await conn.execute("""
            DELETE FROM payments WHERE id = $1
        """, payment_id)

# --- Надбавки ---
async def set_installer_rate(installer_id, months, percent):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO installer_rates (installer_id, months, percent)
            VALUES ($1, $2, $3)
            ON CONFLICT (installer_id, months) DO UPDATE SET percent = $3
        """, installer_id, months, percent)

async def get_installer_rate(installer_id, months):
    async with pool.acquire() as conn:
        result = await conn.fetchval("SELECT percent FROM installer_rates WHERE installer_id = $1 AND months = $2", installer_id, months)
        if result is None:
            return round(months * 4, 2)  # default 4% per month
        return result

# --- Баланс ---
async def get_installer_balance(installer_id):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM installer_balance WHERE installer_id = $1", installer_id)

async def create_balance_if_not_exists(installer_id):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO installer_balance (installer_id)
            VALUES ($1) ON CONFLICT (installer_id) DO NOTHING
        """, installer_id)

async def update_balance(installer_id, in_rotation=None, in_hand=None):
    async with pool.acquire() as conn:
        if in_rotation is not None:
            await conn.execute("UPDATE installer_balance SET in_rotation = $1 WHERE installer_id = $2", in_rotation, installer_id)
        if in_hand is not None:
            await conn.execute("UPDATE installer_balance SET in_hand = $1 WHERE installer_id = $2", in_hand, installer_id)

# --- Чёрный список ---
async def is_blacklisted(phone_number):
    async with pool.acquire() as conn:
        return await conn.fetchval("SELECT 1 FROM blacklist WHERE phone_number = $1", phone_number)

async def add_to_blacklist(phone_number, reason, added_by):
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO blacklist (phone_number, reason, added_by)
            VALUES ($1, $2, $3)
        """, phone_number, reason, added_by)

# --- Автонапоминания ---
async def get_notify_status(installer_id):
    async with pool.acquire() as conn:
        result = await conn.fetchval("SELECT notify_enabled FROM installer_balance WHERE installer_id = $1", installer_id)
        return bool(result)

async def toggle_notify(installer_id, enable: bool):
    async with pool.acquire() as conn:
        await conn.execute("UPDATE installer_balance SET notify_enabled = $1 WHERE installer_id = $2", enable, installer_id)

# --- Проверка клиента по ФИО + ДР ---
async def find_clients_by_name_passport(full_name, passport_number):
    async with pool.acquire() as conn:
        return await conn.fetch("""
            SELECT * FROM clients WHERE full_name ILIKE $1 AND passport_number = $2
        """, full_name, passport_number)

# --- Просроченные ---
async def get_prosrochki_by_installer(installer_id):
    async with pool.acquire() as conn:
        return await conn.fetch("""
            SELECT c.full_name, c.phone_number, i.total_amount, i.remaining_amount, i.months, i.monthly_payment, i.start_date
            FROM clients c
            JOIN installments i ON c.id = i.client_id
            WHERE c.installer_id = $1
        """, installer_id)

async def get_installment_by_id(installment_id):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM installments WHERE id = $1", installment_id)

async def set_payment_amount(payment_id, amount):
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE payments SET amount = $1 WHERE id = $2", amount, payment_id
        )

async def get_all_installments_by_client_id(client_id):
    async with pool.acquire() as conn:
        return await conn.fetch(
            "SELECT * FROM installments WHERE client_id = $1 ORDER BY id DESC", client_id
        )


async def extend_installer_access(installer_id, days=180):
    async with pool.acquire() as conn:
        await conn.execute("""
            UPDATE installers
            SET access_until = GREATEST(access_until, CURRENT_DATE) + $1 * INTERVAL '1 day'
            WHERE id = $2
        """, days, installer_id)



async def get_db_size_mb():
    async with pool.acquire() as conn:
        size_bytes = await conn.fetchval("SELECT pg_database_size(current_database());")
        size_mb = round(size_bytes / 1024 / 1024, 1)
        return size_mb

async def get_all_clients_by_telegram(telegram_id):
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM clients WHERE telegram_id = $1", telegram_id)


async def get_client_by_phone_and_installer(phone_number, installer_id):
    async with pool.acquire() as conn:
        return await conn.fetchrow("""
            SELECT * FROM clients WHERE phone_number = $1 AND installer_id = $2
        """, phone_number, installer_id)