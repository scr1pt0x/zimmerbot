import hashlib
import httpx
import logging
from datetime import datetime

# ⚠️ Сейчас включён тестовый терминал
TERMINAL_KEY = "1744963951979DEMO"
PASSWORD = "mdkv%v&iEH6b4#hA"
INIT_URL = "https://securepay.tinkoff.ru/v2/Init"


def generate_token(data: dict, password: str) -> str:
    fields = {k: v for k, v in data.items() if k != "DATA"}
    fields["Password"] = password
    sorted_items = sorted(fields.items())
    token_string = "".join(str(v) for _, v in sorted_items)
    return hashlib.sha256(token_string.encode()).hexdigest()


async def init_payment(telegram_id: int, amount: int, description: str = "Оплата доступа"):
    order_id = f"access_{telegram_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    data = {
        "TerminalKey": TERMINAL_KEY,
        "Amount": amount * 100,
        "OrderId": order_id,
        "Description": description,
        "PayType": "ALL"  # позволяет выбрать СБП или карту
    }

    data["Token"] = generate_token(data, PASSWORD)

    async with httpx.AsyncClient() as client:
        r = await client.post(INIT_URL, json=data)
        r.raise_for_status()
        response = r.json()
        logging.info(f"Tinkoff init response: {response}")
        if response.get("Success"):
            return response["PaymentURL"]
        return None