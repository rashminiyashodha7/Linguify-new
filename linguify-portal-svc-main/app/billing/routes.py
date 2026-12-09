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
from app.billing.entitlements import entitlement, consume
from app.utils.auth_check import validate_token, internal_only

billing_bp = Blueprint('billing', __name__, url_prefix='/api/billing')
internal_billing_bp = Blueprint('internal_billing', __name__, url_prefix='/internal/billing')

DEV_MODE = os.getenv("BILLING_DEV_MODE", "false").lower() == "true"
STATUS = {"2": "paid", "0": "pending", "-1": "cancelled", "-2": "failed", "-3": "chargedback"}


@billing_bp.route('/plans', methods=['GET'])
def plans():
    return jsonify({"currency": "LKR", "currencies": list(CURRENCIES), "usd_rate": USD_RATE,
                    "plans": public_catalogue(), "dev_mode": DEV_MODE}), 200


@billing_bp.route('/me', methods=['GET'])
@validate_token
def me():
    return jsonify(entitlement(request.user.get('user_id'), request.user.get('role'))), 200


@billing_bp.route('/checkout', methods=['POST'])
@validate_token
def checkout():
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
    order_id = "LNG" + uuid.uuid4().hex[:16].upper()
    db.session.add(Payment(order_id=order_id, user_id=request.user.get('user_id'), plan_code=code, seats=seats,
                           amount=amount, currency=currency))
    db.session.commit()
    item = plan["name"] + (f" x {seats} learners" if code == 'institution' else "")
    form = payhere.checkout_fields(order_id, amount, item, {"email": data.get("email", "")}, currency)
    return jsonify({"order_id": order_id, "amount": float(amount), "currency": currency, "dev_mode": DEV_MODE,
                    "payhere": form}), 201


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


@billing_bp.route('/payhere/notify', methods=['POST'])
def payhere_notify():
    """Server-to-server callback from PayHere. Trusted only when its signature and amount match."""
    form = request.form.to_dict()
    cfg = payhere.config()
    if not cfg["merchant_secret"] or not payhere.verify_notify(form, cfg["merchant_secret"]) \
            or form.get("merchant_id") != cfg["merchant_id"]:
        return "invalid signature", 400
    payment = Payment.query.get(form.get("order_id", ""))
    if payment is None:
        return "unknown order", 404
    if form.get("payhere_currency") != payment.currency or \
            Decimal(form.get("payhere_amount", "0")) != Decimal(payment.amount):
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


@billing_bp.route('/dev/complete/<order_id>', methods=['POST'])
@validate_token
def dev_complete(order_id):
    """Demonstration only (BILLING_DEV_MODE=true): completes an order without a real payment."""
    if not DEV_MODE:
        return jsonify({"error": "Not found"}), 404
    payment = Payment.query.get(order_id)
    if payment is None or payment.user_id != request.user.get('user_id'):
        return jsonify({"error": "Not found"}), 404
    if payment.status != "paid":
        payment.status, payment.method, payment.paid_at = "paid", "DEMO", datetime.utcnow()
        _activate(payment)
        db.session.commit()
    return jsonify(payment.to_dict()), 200


@internal_billing_bp.route('/consume', methods=['POST'])
@internal_only
def internal_consume():
    """Called by other services before a metered action. 402 means the plan's allowance is used up."""
    data = request.get_json() or {}
    allowed, ent = consume(data.get('user_id'), data.get('role'), data.get('kind'), data.get('ref'))
    return jsonify({"allowed": allowed, **ent}), (200 if allowed else 402)
