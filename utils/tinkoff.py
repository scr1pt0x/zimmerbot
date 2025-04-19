import hashlib
import httpx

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
    data = {
        "TerminalKey": TERMINAL_KEY,
        "Amount": amount * 100,
        "OrderId": f"access_{telegram_id}",
        "Description": description
    }

    data["Token"] = generate_token(data, PASSWORD)

    async with httpx.AsyncClient() as client:
        r = await client.post(INIT_URL, json=data)
        r.raise_for_status()
        response = r.json()
        if response.get("Success"):
            return response["PaymentURL"]
        return None