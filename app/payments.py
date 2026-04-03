from datetime import datetime, timedelta

import requests
from flask import current_app


# ---------------------------------------------------------------------------
# Pesapal v3
# ---------------------------------------------------------------------------

_pesapal_cache = {
    "token": None,
    "token_expires_at": None,
    "ipn_id": None,
}


def _pesapal_base_url():
    env = current_app.config.get("PESAPAL_ENV", "sandbox")
    if env == "live":
        return "https://pay.pesapal.com/v3"
    return "https://cybqa.pesapal.com/pesapalv3"


def _pesapal_token():
    now = datetime.utcnow()
    if (
        _pesapal_cache["token"]
        and _pesapal_cache["token_expires_at"]
        and now < _pesapal_cache["token_expires_at"]
    ):
        return _pesapal_cache["token"]

    current_app.logger.debug("Pesapal: refreshing auth token")
    resp = requests.post(
        f"{_pesapal_base_url()}/api/Auth/RequestToken",
        json={
            "consumer_key": current_app.config["PESAPAL_CONSUMER_KEY"],
            "consumer_secret": current_app.config["PESAPAL_CONSUMER_SECRET"],
        },
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()
    _pesapal_cache["token"] = data["token"]
    _pesapal_cache["token_expires_at"] = now + timedelta(minutes=4, seconds=30)
    current_app.logger.debug("Pesapal: token refreshed successfully")
    return _pesapal_cache["token"]


def _pesapal_headers():
    return {"Authorization": f"Bearer {_pesapal_token()}", "Content-Type": "application/json"}


def get_or_register_pesapal_ipn(ipn_url):
    """Register our IPN URL with Pesapal and cache the returned ipn_id."""
    if _pesapal_cache["ipn_id"]:
        return _pesapal_cache["ipn_id"]

    current_app.logger.info("Pesapal: registering IPN URL %s", ipn_url)
    resp = requests.post(
        f"{_pesapal_base_url()}/api/URLSetup/RegisterIPN",
        headers=_pesapal_headers(),
        json={"url": ipn_url, "ipn_notification_type": "GET"},
        timeout=20,
    )
    resp.raise_for_status()
    ipn_id = resp.json()["ipn_id"]
    _pesapal_cache["ipn_id"] = ipn_id
    current_app.logger.info("Pesapal: IPN registered, ipn_id=%s", ipn_id)
    return ipn_id


def submit_pesapal_order(merchant_reference, amount, description, callback_url, notification_id, billing):
    """
    Submit an order to Pesapal.

    billing dict keys: email_address, phone_number, first_name, last_name, country_code
    Returns Pesapal response dict with redirect_url and order_tracking_id.
    """
    currency = current_app.config.get("PESAPAL_CURRENCY", "KES")
    payload = {
        "id": merchant_reference,
        "currency": currency,
        "amount": float(amount),
        "description": description,
        "callback_url": callback_url,
        "notification_id": notification_id,
        "billing_address": billing,
    }
    current_app.logger.info(
        "Pesapal: submitting order ref=%s amount=%s %s",
        merchant_reference,
        payload["amount"],
        payload["currency"],
    )
    resp = requests.post(
        f"{_pesapal_base_url()}/api/Transactions/SubmitOrderRequest",
        headers=_pesapal_headers(),
        json=payload,
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()
    current_app.logger.info(
        "Pesapal: order submitted ref=%s tracking_id=%s",
        merchant_reference,
        data.get("order_tracking_id"),
    )
    return data


def get_pesapal_transaction_status(order_tracking_id):
    """Query the status of a Pesapal transaction. status_code: 1=Completed, 2=Failed, 3=Reversed."""
    current_app.logger.debug("Pesapal: querying status for tracking_id=%s", order_tracking_id)
    resp = requests.get(
        f"{_pesapal_base_url()}/api/Transactions/GetTransactionStatus",
        headers=_pesapal_headers(),
        params={"orderTrackingId": order_tracking_id},
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()
    current_app.logger.info(
        "Pesapal: status for tracking_id=%s => status_code=%s payment_method=%s",
        order_tracking_id,
        data.get("status_code"),
        data.get("payment_method"),
    )
    return data
