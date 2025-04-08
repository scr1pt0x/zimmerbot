![Build](https://img.shields.io/badge/ZimmerBot-Running-green?style=flat-square&logo=telegram)

# ⚡️ ZimmerBot

🔥 Telegram-бот для управления рассрочками.  
Создан по архитектуре **Scr1ptox™**. Работает как кредитное бюро.

---

## 🚀 Возможности

- 👤 Регистрация клиентов и рассрочников  
- 💸 Расчёт рассрочек (гость / клиент / рассрочник)  
- 📤 Отправка и подтверждение чеков  
- 🔁 Автоматические напоминания о платеже  
- 🔐 Ограничение доступа к кабинету на 180 дней  
- 📂 Заявки на продление доступа (с подтверждением чека)  
- 🛠 Админ-панель: заявки, управление, продление  
- 📊 Просмотр объёма БД (память в МБ)  

---

## 📦 Установка

```bash
git clone https://github.com/scr1ptox/zimmerbot.git
cd zimmerbot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## 🧠 Требования

- Python 3.11+  
- PostgreSQL 13+  
- Aiogram 3.x  
- Render / VPS / локальный запуск  

---

## 🛠 Быстрый запуск

```bash
cp .env.example .env  # создать конфигурацию
# Вставь свой BOT_TOKEN и данные PostgreSQL

python main.py
```

---

## 📈 История версий

- `v1.4.2` — округление сумм, отображение "оплачено", платежи через 3 дня  
- `v1.4.1` — мониторинг объёма БД (📊 Память в БД)  
- `v1.4.0` — доступ на 180 дней, продление, уведомления

📄 [CHANGELOG.md](./CHANGELOG.md)

---

## 👑 Автор

**Scr1ptox** — архитектор рассрочек, контролёр ролей, мастер Git.  
🔗 [github.com/scr1ptox](https://github.com/scr1ptox)

---

## 🧱 Лицензия

MIT — делай с ZimmerBot что хочешь. Только не хуже, чем Scr1ptox.