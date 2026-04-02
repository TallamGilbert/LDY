import requests
from flask import current_app


def initialize_paystack_payment(email, amount, reference, callback_url, metadata=None):
    url = f"{current_app.config['PAYSTACK_BASE_URL']}/transaction/initialize"
    headers = {
        "Authorization": f"Bearer {current_app.config['PAYSTACK_SECRET_KEY']}",
        "Content-Type": "application/json",
    }
    configured_currency = (current_app.config.get("PAYSTACK_CURRENCY", "") or "").strip()
    payload = {
        "email": email,
        "amount": int(amount),
        "reference": reference,
        "callback_url": callback_url,
        "metadata": metadata or {},
    }
    if configured_currency:
        payload["currency"] = configured_currency
    response = requests.post(url, headers=headers, json=payload, timeout=20)

    # Some merchant accounts reject explicit currency values.
    # Retry without currency to allow Paystack use merchant default currency.
    if response.status_code == 403:
        body = response.json()
        if configured_currency and body.get("code") == "unsupported_currency":
            payload.pop("currency", None)
            response = requests.post(url, headers=headers, json=payload, timeout=20)

    response.raise_for_status()
    return response.json()


def verify_paystack_payment(reference):
    url = f"{current_app.config['PAYSTACK_BASE_URL']}/transaction/verify/{reference}"
    headers = {"Authorization": f"Bearer {current_app.config['PAYSTACK_SECRET_KEY']}"}
    response = requests.get(url, headers=headers, timeout=20)
    response.raise_for_status()
    return response.json()
