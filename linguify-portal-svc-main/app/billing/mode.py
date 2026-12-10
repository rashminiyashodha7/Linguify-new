"""Payment mode, chosen by the administrator (Admin > System) and kept in the database, so it changes at once:

  off   pilot period: plans and prices are shown, but nothing can be bought and no order is created
  demo  demonstration (viva): the whole purchase runs, but no money is taken. With PayHere sandbox keys in the
        portal .env the browser goes to PayHere's own sandbox checkout (test cards only); without them it goes
        to Linguify's demonstration checkout, which sends the same signed notification PayHere would send, so
        the server's verification (signature, merchant, amount and currency) is exactly the one used for real
        payments
  live  real payments through PayHere (needs PAYHERE_MERCHANT_ID, PAYHERE_MERCHANT_SECRET and PAYHERE_SANDBOX=false)

Until an administrator chooses, BILLING_MODE in the .env applies (older BILLING_DEV_MODE=true means demo).
"""
import os
from app.models import db
from app.billing.models import AppSetting
from app.billing import payhere

MODES = ("off", "demo", "live")
KEY = "billing_mode"


def _env_default():
    m = os.getenv("BILLING_MODE", "").strip().lower()
    if m in MODES:
        return m
    return "demo" if os.getenv("BILLING_DEV_MODE", "false").lower() == "true" else "live"


def billing_mode():
    try:
        row = AppSetting.query.get(KEY)
    except Exception:  # noqa: BLE001  (table not created yet)
        db.session.rollback()
        row = None
    return row.value if row and row.value in MODES else _env_default()


def set_billing_mode(mode, by=None):
    if mode not in MODES:
        raise ValueError("mode must be off, demo or live")
    row = AppSetting.query.get(KEY)
    if row is None:
        db.session.add(AppSetting(key=KEY, value=mode, updated_by=by))
    else:
        row.value, row.updated_by = mode, by
    db.session.commit()


def status():
    """What the console and the Pricing page need to know (never the keys themselves)."""
    c = payhere.config()
    keys = bool(c["merchant_id"] and c["merchant_secret"])
    mode = billing_mode()
    if mode == "demo":
        gateway = "payhere_sandbox" if keys and c["sandbox"] else "linguify_demo"
    elif mode == "live":
        gateway = "payhere_live" if keys and not c["sandbox"] else "not_ready"
    else:
        gateway = "none"
    return {"mode": mode, "gateway": gateway, "payhere_keys": keys, "payhere_sandbox": c["sandbox"],
            "notify_url": c["notify_url"]}
