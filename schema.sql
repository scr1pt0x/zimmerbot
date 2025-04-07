-- Админы
CREATE TABLE admins (
    id SERIAL PRIMARY KEY,
    telegram_id BIGINT UNIQUE NOT NULL
);

-- Рассрочники
CREATE TABLE installers (
    id SERIAL PRIMARY KEY,
    telegram_id BIGINT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    phone_number TEXT NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    access_until DATE, -- 🔥 доступ ограничен
    created_at TIMESTAMP DEFAULT NOW()
);

-- Заявки от рассрочников
CREATE TABLE installer_requests (
    id SERIAL PRIMARY KEY,
    telegram_id BIGINT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    phone_number TEXT NOT NULL,
    payment_proof TEXT,
    requested_at TIMESTAMP DEFAULT NOW()
);

-- Клиенты
CREATE TABLE clients (
    id SERIAL PRIMARY KEY,
    installer_id INTEGER REFERENCES installers(id) ON DELETE SET NULL,
    full_name TEXT NOT NULL DEFAULT 'Ожидание',
    phone_number TEXT NOT NULL,
    telegram_id BIGINT,
    created_at TIMESTAMP DEFAULT NOW(),
    passport_number TEXT
);

-- Рассрочки
CREATE TABLE installments (
    id SERIAL PRIMARY KEY,
    client_id INTEGER REFERENCES clients(id) ON DELETE CASCADE,
    total_amount NUMERIC NOT NULL,
    item_price NUMERIC DEFAULT 0,
    months INTEGER NOT NULL,
    monthly_payment NUMERIC NOT NULL,
    first_payment NUMERIC DEFAULT 0,
    remaining_amount NUMERIC NOT NULL,
    start_date DATE NOT NULL DEFAULT CURRENT_DATE,
    item_name TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Платежи
CREATE TABLE payments (
    id SERIAL PRIMARY KEY,
    installment_id INTEGER REFERENCES installments(id) ON DELETE CASCADE,
    amount NUMERIC NOT NULL,
    is_confirmed BOOLEAN DEFAULT FALSE,
    proof TEXT,
    paid_at DATE DEFAULT CURRENT_DATE
);

-- Надбавки по сроку
CREATE TABLE installer_rates (
    id SERIAL PRIMARY KEY,
    installer_id INTEGER REFERENCES installers(id) ON DELETE CASCADE,
    months INTEGER NOT NULL,
    percent NUMERIC NOT NULL,
    UNIQUE(installer_id, months)
);

-- Баланс рассрочника
CREATE TABLE installer_balance (
    id SERIAL PRIMARY KEY,
    installer_id INTEGER UNIQUE REFERENCES installers(id) ON DELETE CASCADE,
    in_rotation NUMERIC DEFAULT 0,
    in_hand NUMERIC DEFAULT 0,
    notify_enabled BOOLEAN DEFAULT TRUE
);

-- Чёрный список
CREATE TABLE blacklist (
    id SERIAL PRIMARY KEY,
    phone_number TEXT NOT NULL,
    reason TEXT,
    added_by INTEGER REFERENCES installers(id),
    added_at TIMESTAMP DEFAULT NOW()
);

-- 🔁 Заявки на продление доступа
CREATE TABLE access_renew_requests (
    id SERIAL PRIMARY KEY,
    installer_id INTEGER REFERENCES installers(id) ON DELETE CASCADE,
    file_id TEXT,
    submitted_at TIMESTAMP DEFAULT NOW()
);