"""Subscription and billing endpoints (thesis Sections 4.10 and 6.4.9)."""
import os
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from flask import Blueprint, request, jsonify
from app.models import db
from app.billing.models import Subscription, Payment
from app.billing.plans import PLANS, public_catalogue, audience_of, CURRENCIES, USD_RATE
from app.billing import payhere
from app.billing.mode import billing_mode, status as billing_status
from app.billing.entitlements import entitlement, consume
from app.utils.auth_check import validate_token, internal_only

billing_bp = Blueprint('billing', __name__, url_prefix='/api/billing')
internal_billing_bp = Blueprint('internal_billing', __name__, url_prefix='/internal/billing')

STATUS = {"2": "paid", "0": "pending", "-1": "cancelled", "-2": "failed", "-3": "chargedback"}


@billing_bp.route('/plans', methods=['GET'])
def plans():
    st = billing_status()
    return jsonify({"currency": "LKR", "currencies": list(CURRENCIES), "usd_rate": USD_RATE,
                    "plans": public_catalogue(), "mode": st["mode"], "gateway": st["gateway"],
                    "dev_mode": st["mode"] == "demo"}), 200


@billing_bp.route('/me', methods=['GET'])
@validate_token
def me():
    return jsonify(entitlement(request.user.get('user_id'), request.user.get('role'))), 200


@billing_bp.route('/checkout', methods=['POST'])
@validate_token
def checkout():
    st = billing_status()
    if st["mode"] == "off":
        return jsonify({"error": "Payments are switched off during the pilot: every feature is free.",
                        "code": "payments_off"}), 403
    if st["gateway"] == "not_ready":
        return jsonify({"error": "Payments are not set up yet. Please try again later.", "code": "not_ready"}), 503
    data = request.get_json() or {}
    code = data.get('plan_code')
    plan = PLANS.get(code)
    if not plan or plan["price"] <= 0:
        return jsonify({"error": "Choose a paid plan"}), 400
    if plan["audience"] != audience_of(request.user.get('role')):
        return jsonify({"error": "This plan is not available for your account type"}), 403
    seats = 1
    if code == 'institution':
        try:
            seats = int(data.get('seats', plan["min_seats"]))
        except (TypeError, ValueError):
            return jsonify({"error": "seats must be a number"}), 400
        if seats < plan["min_seats"]:
            return jsonify({"error": f"An institution licence starts at {plan['min_seats']} learners"}), 400
    # LKR for Sri Lanka; US dollars for learners and organisations abroad (PayHere accepts both)
    currency = data.get('currency') if data.get('currency') in CURRENCIES else 'LKR'
    amount = Decimal(str(plan["price"] if currency == 'LKR' else plan["price_usd"])) * seats
    demo = st["gateway"] == "linguify_demo"
    # DMO orders belong to the demonstration checkout and can never become real payments
    order_id = ("DMO" if demo else "LNG") + uuid.uuid4().hex[:16].upper()
    db.session.add(Payment(order_id=order_id, user_id=request.user.get('user_id'), plan_code=code, seats=seats,
                           amount=amount, currency=currency))
    db.session.commit()
    item = plan["name"] + (f" x {seats} learners" if code == 'institution' else "")
    if demo:
        return jsonify({"order_id": order_id, "amount": float(amount), "currency": currency, "mode": "demo",
                        "gateway": "linguify_demo", "checkout_url": f"/billing/checkout?order={order_id}"}), 201
    form = payhere.checkout_fields(order_id, amount, item, {"email": data.get("email", "")}, currency)
    return jsonify({"order_id": order_id, "amount": float(amount), "currency": currency, "mode": st["mode"],
                    "gateway": st["gateway"], "payhere": form}), 201


def _activate(payment):
    """Gives the user the plan they paid for. Safe to call twice for the same order."""
    if Subscription.query.filter_by(order_id=payment.order_id).first():
        return
    plan = PLANS[payment.plan_code]
    now = datetime.utcnow()
    current = (Subscription.query.filter(Subscription.user_id == payment.user_id, Subscription.status == 'active',
                                         Subscription.plan_code == payment.plan_code, Subscription.period_end > now)
               .order_by(Subscription.period_end.desc()).first())
    start = current.period_end if current else now      # renewing early extends the current period
    db.session.add(Subscription(user_id=payment.user_id, plan_code=payment.plan_code, seats=payment.seats,
                                period_start=start if current else now,
                                period_end=start + timedelta(days=plan["days"]), order_id=payment.order_id))


def process_notification(form, merchant_secret, merchant_id):
    """Applies one payment notification and returns (reason, http_status). Used for PayHere's real notifications
    and for the demonstration checkout alike, so the demonstration runs exactly the checks a real payment gets:
    the signature, the merchant, the order, and the amount and currency the order was created with."""
    if not merchant_secret or not payhere.verify_notify(form, merchant_secret) or form.get("merchant_id") != merchant_id:
        return "invalid signature", 400
    payment = Payment.query.get(form.get("order_id", ""))
    if payment is None:
        return "unknown order", 404
    try:
        paid_amount = Decimal(form.get("payhere_amount", "0"))
    except ArithmeticError:
        return "amount mismatch", 400
    if form.get("payhere_currency") != payment.currency or paid_amount != Decimal(payment.amount):
        return "amount mismatch", 400
    status = STATUS.get(str(form.get("status_code")), "failed")
    if payment.status != "paid":
        payment.status = status
        payment.payhere_payment_id = form.get("payment_id")
        payment.method = form.get("method")
        if status == "paid":
            payment.paid_at = datetime.utcnow()
            _activate(payment)
    elif status == "chargedback":
        payment.status = status
        Subscription.query.filter_by(order_id=payment.order_id).update({"status": "cancelled"})
    db.session.commit()
    return "ok", 200


@billing_bp.route('/payhere/notify', methods=['POST'])
def payhere_notify():
    """Server-to-server callback from PayHere. Trusted only when its signature and amount match."""
    form = request.form.to_dict()
    if form.get("order_id", "").startswith("DMO"):
        return "unknown order", 404       # demonstration orders are never settled from outside
    cfg = payhere.config()
    reason, code = process_notification(form, cfg["merchant_secret"], cfg["merchant_id"])
    return reason, code


@billing_bp.route('/order/<order_id>', methods=['GET'])
@validate_token
def order_status(order_id):
    payment = Payment.query.get(order_id)
    if payment is None or payment.user_id != request.user.get('user_id'):
        return jsonify({"error": "Not found"}), 404
    return jsonify(payment.to_dict()), 200


@billing_bp.route('/history', methods=['GET'])
@validate_token
def history():
    rows = Payment.query.filter_by(user_id=request.user.get('user_id')).order_by(Payment.created_at.desc()).all()
    return jsonify({"payments": [p.to_dict() for p in rows]}), 200


# The demonstration checkout signs its notification with its own key and merchant id, never the real ones, so a
# demonstration order cannot be confused with a real payment (its order id also starts with DMO).
DEMO_MERCHANT = "DEMO"
DEMO_SECRET = os.getenv("BILLING_DEMO_SECRET", "linguify-demonstration-only")
DEMO_REASONS = {"ok": "verified", "invalid signature": "signature", "amount mismatch": "amount",
                "unknown order": "order"}


def _demo_order(order_id):
    payment = Payment.query.get(order_id)
    if billing_mode() != "demo" or payment is None or not order_id.startswith("DMO") \
            or payment.user_id != request.user.get('user_id'):
        return None
    return payment


@billing_bp.route('/demo/<order_id>', methods=['GET'])
@validate_token
def demo_order(order_id):
    payment = _demo_order(order_id)
    if payment is None:
        return jsonify({"error": "Not found"}), 404
    plan = PLANS.get(payment.plan_code, {})
    return jsonify({**payment.to_dict(), "plan_name": plan.get("name"), "billing": plan.get("billing"),
                    "days": plan.get("days")}), 200


@billing_bp.route('/demo/<order_id>/pay', methods=['POST'])
@validate_token
def demo_pay(order_id):
    """Demonstration only (payment mode "demo"): builds the notification PayHere would send for this order, signs
    it, and passes it to the same verification as a real payment. outcome: paid, declined, or tampered (the amount
    is changed after signing, as an attacker would, so the server must refuse it and activate nothing)."""
    payment = _demo_order(order_id)
    if payment is None:
        return jsonify({"error": "Not found"}), 404
    outcome = (request.get_json() or {}).get("outcome", "paid")
    if outcome not in ("paid", "declined", "tampered"):
        return jsonify({"error": "outcome must be paid, declined or tampered"}), 400
    amount, currency = payhere.amount_text(payment.amount), payment.currency
    code = "-2" if outcome == "declined" else "2"
    form = {"merchant_id": DEMO_MERCHANT, "order_id": order_id, "payhere_amount": amount,
            "payhere_currency": currency, "status_code": code, "payment_id": "DEMO" + order_id[3:13],
            "method": "DEMO",
            "md5sig": payhere.notify_signature(DEMO_MERCHANT, order_id, amount, currency, code, DEMO_SECRET)}
    if outcome == "tampered":
        form["payhere_amount"] = payhere.amount_text(1)   # changed after signing: the signature no longer matches
    reason, http = process_notification(form, DEMO_SECRET, DEMO_MERCHANT)
    db.session.refresh(payment)
    return jsonify({"outcome": outcome, "accepted": http == 200, "check": DEMO_REASONS.get(reason, reason),
                    "sent": {k: v for k, v in form.items()}, "order": payment.to_dict()}), 200


@internal_billing_bp.route('/consume', methods=['POST'])
@internal_only
def internal_consume():
    """Called by other services before a metered action. 402 means the plan's allowance is used up."""
    data = request.get_json() or {}
    allowed, ent = consume(data.get('user_id'), data.get('role'), data.get('kind'), data.get('ref'))
    return jsonify({"allowed": allowed, **ent}), (200 if allowed else 402)
