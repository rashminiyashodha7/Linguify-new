"""Admin console endpoints: platform overview from every service, payments, and the right to erasure."""
import os
from collections import Counter
from datetime import datetime, timedelta

import requests
from flask import Blueprint, request, jsonify

from app.models import db, Classroom, TeacherInquiry
from app.billing.models import Payment, Subscription, UsageEvent
from app.billing.plans import PLANS
from app.utils.auth_check import require_roles, internal_headers

admin_bp = Blueprint('admin', __name__, url_prefix='/api/portal/admin')

IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")
ORCHESTRATOR_SVC = os.getenv("ORCHESTRATOR_SVC_URL", "http://127.0.0.1:5002")
ASSESSMENT_SVC = os.getenv("ASSESSMENT_SVC_URL", "http://127.0.0.1:5003")
LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")
SERVICES = {"identity": IDENTITY_SVC, "orchestrator": ORCHESTRATOR_SVC, "assessment": ASSESSMENT_SVC,
            "learning": LEARNING_SVC}


def _get(url):
    try:
        res = requests.get(url, timeout=15, headers=internal_headers())
        return res.json() if res.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


def _health():
    status = {"portal": "up"}
    for name, base in SERVICES.items():
        try:
            requests.get(f"{base}/", timeout=3)
            status[name] = "up"
        except requests.RequestException:
            status[name] = "down"
    return status


def _billing_stats():
    paid = Payment.query.filter_by(status='paid').all()
    since = datetime.utcnow() - timedelta(days=30)
    now = datetime.utcnow()
    active = Subscription.query.filter(Subscription.status == 'active', Subscription.period_end > now).all()
    return {
        "revenue_total": float(sum(p.amount for p in paid)),
        "revenue_30d": float(sum(p.amount for p in paid if p.paid_at and p.paid_at >= since)),
        "currency": "LKR",
        "paid_orders": len(paid),
        "demo_orders": sum(1 for p in paid if p.method == "DEMO"),
        "active_subscriptions": dict(Counter(PLANS.get(s.plan_code, {}).get("name", s.plan_code) for s in active)),
        "usage_30d": dict(Counter(u.kind for u in UsageEvent.query.filter(UsageEvent.created_at >= since).all())),
    }


@admin_bp.route('/overview', methods=['GET'])
@require_roles('Admin')
def overview():
    return jsonify({
        "users": _get(f"{IDENTITY_SVC}/api/auth/admin/stats"),
        "learning": _get(f"{LEARNING_SVC}/api/learning/admin-stats"),
        "questions": _get(f"{ORCHESTRATOR_SVC}/internal/session/stats"),
        "billing": _billing_stats(),
        "classes": {"classrooms": Classroom.query.count(), "messages": TeacherInquiry.query.count(),
                    "unanswered": TeacherInquiry.query.filter(TeacherInquiry.reply.is_(None)).count()},
        "health": _health(),
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }), 200


@admin_bp.route('/payments', methods=['GET'])
@require_roles('Admin')
def payments():
    rows = Payment.query.order_by(Payment.created_at.desc()).limit(200).all()
    emails = {}
    for uid in {p.user_id for p in rows}:
        user = _get(f"{IDENTITY_SVC}/api/auth/user/{uid}")
        emails[uid] = user.get("email") if user else "(deleted user)"
    return jsonify({"payments": [{**p.to_dict(), "email": emails.get(p.user_id),
                                  "plan_name": PLANS.get(p.plan_code, {}).get("name", p.plan_code)}
                                 for p in rows]}), 200


@admin_bp.route('/users/<user_id>/erase', methods=['POST'])
@require_roles('Admin')
def erase_user(user_id):
    """Right to erasure (PDPA No. 9 of 2022): removes the user's account, scores, sessions, classes and messages
    from every service. Payment records are kept for accounting but no longer linked to the person."""
    if user_id == request.user.get('user_id'):
        return jsonify({"error": "You cannot erase your own account"}), 400
    user = _get(f"{IDENTITY_SVC}/api/auth/user/{user_id}")
    if not user:
        return jsonify({"error": "Not found"}), 404
    if user.get("role") == "Admin":
        return jsonify({"error": "Administrator accounts are removed on the server, not here"}), 400
    report = {}
    for name, url in (("learning", f"{LEARNING_SVC}/api/learning/user/{user_id}"),
                      ("sessions", f"{ORCHESTRATOR_SVC}/internal/session/user/{user_id}")):
        try:
            res = requests.delete(url, timeout=15, headers=internal_headers())
            report[name] = res.json() if res.status_code == 200 else {"error": res.status_code}
        except requests.RequestException as e:
            return jsonify({"error": f"{name} service unavailable; nothing was deleted from the account",
                            "detail": str(e), "report": report}), 503
    TeacherInquiry.query.filter((TeacherInquiry.student_email == user.get("email")) |
                                (TeacherInquiry.teacher_id == user_id)).delete(synchronize_session=False)
    Classroom.query.filter_by(teacher_id=user_id).delete()
    UsageEvent.query.filter_by(user_id=user_id).delete()
    Subscription.query.filter_by(user_id=user_id).delete()
    Payment.query.filter_by(user_id=user_id).update({"user_id": "erased"})
    db.session.commit()
    res = requests.delete(f"{IDENTITY_SVC}/api/auth/admin/users/{user_id}", timeout=15, headers=internal_headers())
    report["account"] = res.json() if res.status_code == 200 else {"error": res.status_code}
    return jsonify({"status": "erased", "report": report}), 200
