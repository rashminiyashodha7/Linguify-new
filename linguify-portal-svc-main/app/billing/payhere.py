"""PayHere Checkout API helpers (https://support.payhere.lk/api-&-mobile-sdk/checkout-api).

hash   = UPPER(md5(merchant_id + order_id + amount + currency + UPPER(md5(merchant_secret))))
md5sig = UPPER(md5(merchant_id + order_id + payhere_amount + payhere_currency + status_code + UPPER(md5(merchant_secret))))
status_code: 2 success, 0 pending, -1 cancelled, -2 failed, -3 charged back
"""
import hashlib
import hmac
import os

SANDBOX_URL = "https://sandbox.payhere.lk/pay/checkout"
LIVE_URL = "https://www.payhere.lk/pay/checkout"


def _md5_upper(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest().upper()


def config():
    return {
        "merchant_id": os.getenv("PAYHERE_MERCHANT_ID", ""),
        "merchant_secret": os.getenv("PAYHERE_MERCHANT_SECRET", ""),
        "sandbox": os.getenv("PAYHERE_SANDBOX", "true").lower() == "true",
        "public_url": os.getenv("PUBLIC_WEB_URL", "http://127.0.0.1:5173").rstrip("/"),
        "notify_url": notify_url(),
    }


def notify_url():
    """Where PayHere's server sends the payment result. It must be reachable from the internet, so it follows the
    public address (through the gateway, /gw/...) unless PAYHERE_NOTIFY_URL gives a public address of its own."""
    own = os.getenv("PAYHERE_NOTIFY_URL", "").strip()
    if own and not any(h in own for h in ("127.0.0.1", "localhost", "192.168.")):
        return own
    public = os.getenv("PUBLIC_WEB_URL", "").strip().rstrip("/")
    if public.startswith("https://"):
        return public + "/gw/api/billing/payhere/notify"
    return own or "http://127.0.0.1:5005/api/billing/payhere/notify"


def amount_text(amount):
    return f"{float(amount):.2f}"


def checkout_hash(merchant_id, order_id, amount, currency, merchant_secret):
    return _md5_upper(merchant_id + order_id + amount_text(amount) + currency + _md5_upper(merchant_secret))


def notify_signature(merchant_id, order_id, payhere_amount, payhere_currency, status_code, merchant_secret):
    return _md5_upper(merchant_id + order_id + payhere_amount + payhere_currency + str(status_code)
                      + _md5_upper(merchant_secret))


def verify_notify(form, merchant_secret):
    expected = notify_signature(form.get("merchant_id", ""), form.get("order_id", ""), form.get("payhere_amount", ""),
                                form.get("payhere_currency", ""), form.get("status_code", ""), merchant_secret)
    return hmac.compare_digest(expected, form.get("md5sig", "").upper())


def checkout_fields(order_id, amount, item, user, currency="LKR"):
    """The form fields the browser posts to PayHere. The hash is made here, on the server."""
    c = config()
    return {
        "action": SANDBOX_URL if c["sandbox"] else LIVE_URL,
        "fields": {
            "merchant_id": c["merchant_id"],
            "return_url": f"{c['public_url']}/billing/return?order={order_id}",
            "cancel_url": f"{c['public_url']}/pricing?cancelled=1",
            "notify_url": c["notify_url"],
            "order_id": order_id,
            "items": item,
            "currency": currency,
            "amount": amount_text(amount),
            "first_name": user.get("first_name") or "Linguify",
            "last_name": user.get("last_name") or "User",
            "email": user.get("email", ""),
            "phone": user.get("phone") or "0000000000",
            "address": "N/A",
            "city": "Colombo",
            "country": "Sri Lanka",
            "hash": checkout_hash(c["merchant_id"], order_id, amount, currency, c["merchant_secret"]),
        },
    }
