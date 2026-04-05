from datetime import datetime, timedelta, timezone

import requests
from flask import current_app

from . import db
from .models import SystemSetting


# ---------------------------------------------------------------------------
# Transaction status helpers
# ---------------------------------------------------------------------------

_STATUS_LABELS = {0: "invalid", 1: "completed", 2: "failed", 3: "reversed"}


def pesapal_status_label(code):
    """Translate a Pesapal numeric status_code to a human-readable string."""
    return _STATUS_LABELS.get(code, "unknown")



# ---------------------------------------------------------------------------
# Pesapal v3
# ---------------------------------------------------------------------------


def _pesapal_base_url():
    env = current_app.config.get("PESAPAL_ENV", "sandbox")
    if env == "live":
        return "https://pay.pesapal.com/v3"
    return "https://cybqa.pesapal.com/pesapalv3"


def _get_setting(key):
    return db.session.get(SystemSetting, key)


def _save_setting(key, value, expires_at=None):
    row = db.session.get(SystemSetting, key)
    if row:
        row.value = value
        row.expires_at = expires_at
    else:
        db.session.add(SystemSetting(key=key, value=value, expires_at=expires_at))


def _pesapal_token():
    """Return a valid bearer token, refreshing from Pesapal if expired.

    The token is persisted in the database so all Gunicorn workers share it
    rather than each maintaining an independent in-process copy.
    """
    now = datetime.now(timezone.utc)
    row = _get_setting("pesapal_token")
    if row and row.value and row.expires_at:
        expires_at = row.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if now < expires_at:
            return row.value

    current_app.logger.debug("Pesapal: refreshing auth token")
    try:
        resp = requests.post(
            f"{_pesapal_base_url()}/api/Auth/RequestToken",
            json={
                "consumer_key": current_app.config["PESAPAL_CONSUMER_KEY"],
                "consumer_secret": current_app.config["PESAPAL_CONSUMER_SECRET"],
            },
            timeout=20,
        )
        resp.raise_for_status()
    except requests.exceptions.Timeout as exc:
        raise RuntimeError("Pesapal auth request timed out.") from exc
    except requests.exceptions.ConnectionError as exc:
        raise RuntimeError(f"Pesapal auth connection failed: {exc}") from exc

    data = resp.json()
    token = data.get("token")
    if not token:
        raise RuntimeError(f"Pesapal auth failed: {data}")
    _save_setting("pesapal_token", token, expires_at=now + timedelta(minutes=4))
    db.session.commit()
    current_app.logger.debug("Pesapal: token refreshed successfully")
    return token


def _pesapal_headers():
    return {"Authorization": f"Bearer {_pesapal_token()}", "Content-Type": "application/json"}


def get_or_register_pesapal_ipn(ipn_url):
    """Register our IPN URL with Pesapal and persist the returned ipn_id.

    The IPN ID is stored in the database so repeated registrations of the same
    URL are avoided across process restarts and multiple workers.
    """
    row = _get_setting("pesapal_ipn_id")
    if row and row.value:
        return row.value

    current_app.logger.info("Pesapal: registering IPN URL %s", ipn_url)
    try:
        resp = requests.post(
            f"{_pesapal_base_url()}/api/URLSetup/RegisterIPN",
            headers=_pesapal_headers(),
            json={"url": ipn_url, "ipn_notification_type": "GET"},
            timeout=20,
        )
        resp.raise_for_status()
    except requests.exceptions.Timeout as exc:
        raise RuntimeError("Pesapal IPN registration timed out.") from exc
    except requests.exceptions.ConnectionError as exc:
        raise RuntimeError(f"Pesapal IPN registration connection failed: {exc}") from exc

    data = resp.json()
    ipn_id = data.get("ipn_id")
    if not ipn_id:
        raise RuntimeError(f"Pesapal IPN registration failed: {data}")
    _save_setting("pesapal_ipn_id", ipn_id)
    db.session.commit()
    current_app.logger.info("Pesapal: IPN registered, ipn_id=%s", ipn_id)
    return ipn_id


def submit_pesapal_order(merchant_reference, amount, description, callback_url, notification_id, billing):
    """Submit an order to Pesapal.

    billing dict keys: email_address, phone_number, first_name, last_name, country_code

    Phone numbers should be in E.164 format (e.g. +254700000000).
    Returns Pesapal response dict with redirect_url and order_tracking_id.
    """
    currency = current_app.config.get("PESAPAL_CURRENCY", "KES")
    payload = {
        "id": merchant_reference,
        "currency": currency,
        "amount": round(float(amount), 2),
        "description": str(description)[:100],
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
    try:
        resp = requests.post(
            f"{_pesapal_base_url()}/api/Transactions/SubmitOrderRequest",
            headers=_pesapal_headers(),
            json=payload,
            timeout=20,
        )
        resp.raise_for_status()
    except requests.exceptions.Timeout as exc:
        raise RuntimeError("Pesapal order submission timed out.") from exc
    except requests.exceptions.ConnectionError as exc:
        raise RuntimeError(f"Pesapal order submission connection failed: {exc}") from exc

    data = resp.json()
    current_app.logger.info(
        "Pesapal: order submitted ref=%s tracking_id=%s",
        merchant_reference,
        data.get("order_tracking_id"),
    )
    return data


def get_pesapal_transaction_status(order_tracking_id):
    """Query the status of a Pesapal transaction.

    status_code values: 0=Invalid, 1=Completed, 2=Failed, 3=Reversed
    Use pesapal_status_label() to convert a code to a human-readable string.
    """
    current_app.logger.debug("Pesapal: querying status for tracking_id=%s", order_tracking_id)
    try:
        resp = requests.get(
            f"{_pesapal_base_url()}/api/Transactions/GetTransactionStatus",
            headers=_pesapal_headers(),
            params={"orderTrackingId": order_tracking_id},
            timeout=20,
        )
        resp.raise_for_status()
    except requests.exceptions.Timeout as exc:
        raise RuntimeError("Pesapal status query timed out.") from exc
    except requests.exceptions.ConnectionError as exc:
        raise RuntimeError(f"Pesapal status query connection failed: {exc}") from exc

    data = resp.json()
    current_app.logger.info(
        "Pesapal: status for tracking_id=%s => status_code=%s (%s) payment_method=%s",
        order_tracking_id,
        data.get("status_code"),
        pesapal_status_label(data.get("status_code")),
        data.get("payment_method"),
    )
    return data
