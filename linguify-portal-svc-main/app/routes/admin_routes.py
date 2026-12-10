"""Admin console endpoints. The portal brings the other services together for the administrator:
platform overview and trends, user detail, plans, payments, the review queue, classes and messages,
the question banks, CSV exports and the right to erasure. Every change is written to the activity log
kept by the identity service."""
import csv
import io
import os
import uuid
from collections import Counter
from datetime import datetime, timedelta

import requests
from flask import Blueprint, Response, request, jsonify

from app.models import (db, Classroom, TeacherInquiry, ScreeningInvite, Application, Invitation, InterestSignal,
                        RecruiterReport, JobRoleRequirement)
from app.billing.models import Payment, Subscription, UsageEvent
from app.billing.plans import PLANS, audience_of
from app.billing.entitlements import entitlement
from app.utils.auth_check import require_roles, internal_headers
from app.models import ClassMessage, MessageReport
from app.services import crypto

admin_bp = Blueprint('admin', __name__, url_prefix='/api/portal/admin')

IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")
ORCHESTRATOR_SVC = os.getenv("ORCHESTRATOR_SVC_URL", "http://127.0.0.1:5002")
ASSESSMENT_SVC = os.getenv("ASSESSMENT_SVC_URL", "http://127.0.0.1:5003")
LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")
SERVICES = {"identity": IDENTITY_SVC, "orchestrator": ORCHESTRATOR_SVC, "assessment": ASSESSMENT_SVC,
            "learning": LEARNING_SVC}


# --- helpers ---------------------------------------------------------------------------------------------

def _get(url, params=None):
    try:
        res = requests.get(url, params=params, timeout=15, headers=internal_headers())
        return res.json() if res.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


def _post(url, payload):
    try:
        res = requests.post(url, json=payload, timeout=15, headers=internal_headers())
        return res.status_code, (res.json() if res.content else {})
    except (requests.RequestException, ValueError) as e:
        return 503, {"error": str(e)}


def _lookup(ids):
    """{user_id: {email, full_name, role, status}} from the identity service in one call."""
    ids = [i for i in set(ids) if i and i != "erased"]
    if not ids:
        return {}
    code, data = _post(f"{IDENTITY_SVC}/api/auth/admin/users/lookup", {"ids": ids})
    return data.get("users", {}) if code == 200 else {}


def _audit(action, target_id=None, target_email=None, detail=None):
    """Records the signed-in administrator's action in the shared activity log (never blocks the action)."""
    _post(f"{IDENTITY_SVC}/api/auth/admin/audit", {"actor_id": request.user.get('user_id'), "action": action,
                                                   "target_id": target_id, "target_email": target_email,
                                                   "detail": detail or {}})


def _health():
    status = {"portal": "up"}
    for name, base in SERVICES.items():
        try:
            requests.get(f"{base}/", timeout=3)
            status[name] = "up"
        except requests.RequestException:
            status[name] = "down"
    return status


def _iso(dt):
    return dt.isoformat() if dt else None


def _csv(filename, header, rows):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header)
    writer.writerows(rows)
    return Response("﻿" + out.getvalue(), mimetype="text/csv",  # BOM: Excel opens Sinhala/Tamil correctly
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


def _plan_name(code):
    return PLANS.get(code, {}).get("name", code)


def _subscription_dict(s, now):
    return {"id": s.id, "plan_code": s.plan_code, "plan_name": _plan_name(s.plan_code), "seats": s.seats,
            "status": s.status if not (s.status == 'active' and s.period_end <= now) else "expired",
            "period_start": _iso(s.period_start), "period_end": _iso(s.period_end), "order_id": s.order_id,
            "granted_by_admin": bool(s.order_id and s.order_id.startswith("ADM")), "created_at": _iso(s.created_at)}


# --- overview and trends ---------------------------------------------------------------------------------

def _billing_stats():
    # demonstration payments (no money taken) are counted separately, never as revenue
    all_paid = Payment.query.filter_by(status='paid').all()
    is_demo = lambda p: p.method == "DEMO" or (p.order_id or "").startswith("DMO")  # noqa: E731
    paid = [p for p in all_paid if not is_demo(p)]
    now = datetime.utcnow()
    since = now - timedelta(days=30)
    active = Subscription.query.filter(Subscription.status == 'active', Subscription.period_end > now).all()
    from app.billing.plans import USD_RATE
    # revenue in LKR; dollar payments are counted at the rate used to set the dollar prices (shown separately too)
    in_lkr = lambda p: float(p.amount) * (USD_RATE if (p.currency or "LKR") == "USD" else 1)  # noqa: E731
    per_day = Counter()
    for p in paid:
        if p.paid_at and p.paid_at >= since:
            per_day[p.paid_at.strftime("%Y-%m-%d")] += in_lkr(p)
    return {
        "revenue_total": sum(in_lkr(p) for p in paid),
        "revenue_30d": sum(in_lkr(p) for p in paid if p.paid_at and p.paid_at >= since),
        "revenue_usd_total": float(sum(p.amount for p in paid if p.currency == "USD")),
        "revenue_per_day_30d": [{"date": d, "revenue": v} for d, v in sorted(per_day.items())],
        "currency": "LKR",
        "paid_orders": len(paid),
        "demo_orders": sum(1 for p in all_paid if is_demo(p)),
        "active_subscriptions": dict(Counter(_plan_name(s.plan_code) for s in active)),
        "usage_30d": dict(Counter(u.kind for u in UsageEvent.query.filter(UsageEvent.created_at >= since).all())),
    }


def _settings():
    from app.billing.mode import status as billing_status
    st = billing_status()
    return {"billing_mode": st["mode"], "billing_gateway": st["gateway"], "payhere_keys": st["payhere_keys"],
            "billing_dev_mode": st["mode"] == "demo", "payhere_sandbox": st["payhere_sandbox"],
            "pilot_no_limits": os.getenv("PILOT_NO_LIMITS", "false").lower() == "true"}


@admin_bp.route('/settings/billing', methods=['POST'])
@require_roles('Admin')
def set_billing():
    """Switches payments off (pilot), to the demonstration (viva) or to real payments, at once."""
    from app.billing.mode import set_billing_mode, MODES
    mode = ((request.get_json() or {}).get("mode") or "").strip().lower()
    if mode not in MODES:
        return jsonify({"error": "mode must be off, demo or live"}), 400
    before = _settings()["billing_mode"]
    set_billing_mode(mode, by=request.user.get('email'))
    _audit("billing_mode", detail={"from": before, "to": mode})
    return jsonify({"settings": _settings()}), 200


@admin_bp.route('/overview', methods=['GET'])
@require_roles('Admin')
def overview():
    return jsonify({
        "users": _get(f"{IDENTITY_SVC}/api/auth/admin/stats"),
        "learning": _get(f"{LEARNING_SVC}/api/learning/admin-stats"),
        "questions": _get(f"{ORCHESTRATOR_SVC}/internal/session/stats"),
        "billing": _billing_stats(),
        "classes": {"classrooms": Classroom.query.count(), "messages": TeacherInquiry.query.count(),
                    "unanswered": TeacherInquiry.query.filter(TeacherInquiry.reply.is_(None)).count(),
                    "reports_open": MessageReport.query.filter_by(status='open').count()},
        "privacy": {"messages_encrypted": crypto.enabled()},
        "contact_new": _contact_new(),
        "health": _health(),
        "settings": _settings(),
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }), 200


def _contact_new():
    from app.models import ContactMessage
    return ContactMessage.query.filter_by(status='new').count()


# --- payments --------------------------------------------------------------------------------------------

def _payment_rows():
    query = Payment.query
    if request.args.get('status'):
        query = query.filter(Payment.status == request.args['status'])
    return query.order_by(Payment.created_at.desc())


@admin_bp.route('/payments', methods=['GET'])
@require_roles('Admin')
def payments():
    rows = _payment_rows().limit(200).all()
    people = _lookup(p.user_id for p in rows)
    return jsonify({"payments": [{**p.to_dict(), "user_id": p.user_id, "method": p.method,
                                  "email": (people.get(p.user_id) or {}).get("email") or "(deleted user)",
                                  "plan_name": _plan_name(p.plan_code)} for p in rows]}), 200


@admin_bp.route('/payments/export', methods=['GET'])
@require_roles('Admin')
def payments_export():
    rows = _payment_rows().all()
    people = _lookup(p.user_id for p in rows)
    _audit("export_payments", detail={"rows": len(rows)})
    return _csv("linguify-payments.csv",
                ["order_id", "email", "plan", "seats", "amount", "currency", "status", "method", "created_at",
                 "paid_at"],
                [[p.order_id, (people.get(p.user_id) or {}).get("email") or "(deleted user)", _plan_name(p.plan_code),
                  p.seats, float(p.amount), p.currency, p.status, p.method or "", _iso(p.created_at) or "",
                  _iso(p.paid_at) or ""] for p in rows])


# --- one user --------------------------------------------------------------------------------------------

@admin_bp.route('/users/<user_id>/detail', methods=['GET'])
@require_roles('Admin')
def user_detail(user_id):
    """Everything about one user in one page: account, scores and sessions, plan and payments, classes."""
    account = _get(f"{IDENTITY_SVC}/api/auth/admin/users/{user_id}")
    if not account:
        return jsonify({"error": "Not found"}), 404
    user = account["user"]
    now = datetime.utcnow()
    codes = [e["class_code"] for e in account.get("enrollments", [])]
    joined = {c.class_code: c for c in Classroom.query.filter(Classroom.class_code.in_(codes)).all()} if codes else {}
    teachers = _lookup(c.teacher_id for c in joined.values())
    taught = Classroom.query.filter_by(teacher_id=user_id).order_by(Classroom.created_at.desc()).all()
    counts = (_get(f"{IDENTITY_SVC}/api/auth/admin/enrollment-counts") or {}).get("counts", {}) if taught else {}
    since = now - timedelta(days=30)
    return jsonify({
        "user": user,
        "enrollments": [{"class_code": code, "class_name": joined[code].class_name if code in joined else None,
                         "teacher": (teachers.get(joined[code].teacher_id) or {}).get("email") if code in joined else None,
                         "joined_at": e["joined_at"]}
                        for e in account.get("enrollments", []) for code in [e["class_code"]]],
        "classes_taught": [{**c.to_dict(), "students": counts.get(c.class_code, 0)} for c in taught],
        # Data minimisation: the administrator sees activity (how many, when), never answers, transcripts, scores
        # or reports; those stay between the learner and the teacher they choose (hosting/ADMIN_PRIVACY.md)
        "learning": _activity_only(_get(f"{LEARNING_SVC}/api/learning/admin/user/{user_id}")),
        "sessions": _sessions_meta((_get(f"{ORCHESTRATOR_SVC}/internal/session/user/{user_id}") or {}).get("sessions")),
        "entitlement": entitlement(user_id, user["role"]) if user["role"] != "Admin" else None,
        "subscriptions": [_subscription_dict(s, now) for s in
                          Subscription.query.filter_by(user_id=user_id).order_by(Subscription.created_at.desc()).all()],
        "payments": [{**p.to_dict(), "plan_name": _plan_name(p.plan_code), "method": p.method} for p in
                     Payment.query.filter_by(user_id=user_id).order_by(Payment.created_at.desc()).all()],
        "usage_30d": dict(Counter(u.kind for u in UsageEvent.query.filter(UsageEvent.user_id == user_id,
                                                                           UsageEvent.created_at >= since).all())),
        "messages": {"sent": TeacherInquiry.query.filter_by(student_email=user["email"]).count(),
                     "received": TeacherInquiry.query.filter_by(teacher_id=user_id).count()},
        "plans": [{"code": code, "name": p["name"], "audience": p["audience"], "days": p["days"]}
                  for code, p in PLANS.items() if p["days"] and p["audience"] == audience_of(user["role"])],
        "trust": _recruiter_trust(user_id) if user["role"] == "Recruiter" else None,
    }), 200


def _activity_only(record):
    """What an administrator may know about a learner's assessments: counts and dates only."""
    if record is None:
        return None
    dates = [x.get("date") for x in record.get("sessions") or [] if x.get("date")]
    return {"total_sessions": record.get("total_sessions", 0), "answers": record.get("answers", 0),
            "pending_review": record.get("pending_review", 0), "last_assessment": max(dates) if dates else None,
            "first_assessment": min(dates) if dates else None, "private": True}


def _sessions_meta(sessions):
    """Assessment sessions without the questions or answers: when, which track, how many parts, finished or not."""
    if sessions is None:
        return None
    return [{"session_id": x.get("session_id"), "created_at": x.get("created_at"), "status": x.get("status"),
             "track": x.get("track"), "parts": len(x.get("tasks") or [])} for x in sessions]


def _recruiter_trust(recruiter_id):
    """A recruiter's organization, contact limits, invitations and the reports learners made about them."""
    from app.services import people
    since = datetime.utcnow() - timedelta(days=30)
    reports = RecruiterReport.query.filter_by(recruiter_id=recruiter_id).order_by(RecruiterReport.created_at.desc()).all()
    return {**people.recruiter_state(recruiter_id),
            "invitations_30d": Invitation.query.filter(Invitation.recruiter_id == recruiter_id,
                                                       Invitation.created_at >= since).count(),
            "screenings_30d": ScreeningInvite.query.filter(ScreeningInvite.recruiter_id == recruiter_id,
                                                           ScreeningInvite.created_at >= since).count(),
            "requirements": JobRoleRequirement.query.filter_by(recruiter_id=recruiter_id).count(),
            "reports": [r.to_dict() for r in reports[:50]]}


@admin_bp.route('/recruiter-reports', methods=['GET'])
@require_roles('Admin')
def recruiter_reports():
    """Learners' reports about recruiters (open first)."""
    status = request.args.get('status')
    q = RecruiterReport.query
    if status:
        q = q.filter_by(status=status)
    rows = q.order_by((RecruiterReport.status != 'open'), RecruiterReport.created_at.desc()).limit(200).all()
    people_ = _lookup([r.recruiter_id for r in rows] + [r.reporter_id for r in rows])
    return jsonify({"reports": [{**r.to_dict(),
                                 "recruiter": (people_.get(r.recruiter_id) or {}).get("email"),
                                 "reporter": (people_.get(r.reporter_id) or {}).get("email")} for r in rows],
                    "open": RecruiterReport.query.filter_by(status='open').count()}), 200


@admin_bp.route('/recruiter-reports/<report_id>', methods=['POST'])
@require_roles('Admin')
def resolve_recruiter_report(report_id):
    """Dismiss a report, or uphold it (the administrator then suspends the account or removes the verification
    in the user's page)."""
    r = RecruiterReport.query.get(report_id)
    if not r:
        return jsonify({"error": "Not found"}), 404
    status = (request.get_json() or {}).get('status')
    if status not in ('dismissed', 'upheld'):
        return jsonify({"error": "status must be dismissed or upheld"}), 400
    r.status, r.resolved_at, r.resolved_by = status, datetime.utcnow(), request.user.get('user_id')
    db.session.commit()
    _audit(f"report_{status}", r.recruiter_id, None, {"report": r.id, "reason": r.reason})
    return jsonify({"report": r.to_dict()}), 200


@admin_bp.route('/users/<user_id>/plan', methods=['POST'])
@require_roles('Admin')
def grant_plan(user_id):
    """Gives a user a plan without a payment (support, scholarships, pilots). No revenue is recorded."""
    account = _get(f"{IDENTITY_SVC}/api/auth/admin/users/{user_id}")
    if not account:
        return jsonify({"error": "Not found"}), 404
    user = account["user"]
    data = request.get_json() or {}
    code = data.get('plan_code')
    plan = PLANS.get(code)
    if not plan or not plan["days"]:
        return jsonify({"error": "Choose a paid plan"}), 400
    if user["role"] == "Admin" or plan["audience"] != audience_of(user["role"]):
        return jsonify({"error": "This plan is not available for this account type"}), 400
    try:
        days = int(data.get('days') or plan["days"])
        seats = int(data.get('seats') or plan.get("min_seats", 1))
    except (TypeError, ValueError):
        return jsonify({"error": "days and seats must be numbers"}), 400
    if not 1 <= days <= 730 or not 1 <= seats <= 100000:
        return jsonify({"error": "days must be between 1 and 730"}), 400
    now = datetime.utcnow()
    current = (Subscription.query.filter(Subscription.user_id == user_id, Subscription.status == 'active',
                                         Subscription.plan_code == code, Subscription.period_end > now)
               .order_by(Subscription.period_end.desc()).first())
    start = current.period_end if current else now  # granting the same plan again extends it
    sub = Subscription(user_id=user_id, plan_code=code, seats=seats, period_start=start,
                       period_end=start + timedelta(days=days), order_id="ADM" + uuid.uuid4().hex[:16].upper())
    db.session.add(sub)
    db.session.commit()
    _audit("grant_plan", user_id, user["email"], {"plan": plan["name"], "days": days, "seats": seats,
                                                  "until": _iso(sub.period_end)})
    return jsonify({"subscription": _subscription_dict(sub, now)}), 201


@admin_bp.route('/subscriptions/<sub_id>/cancel', methods=['POST'])
@require_roles('Admin')
def cancel_subscription(sub_id):
    sub = Subscription.query.get(sub_id)
    if not sub:
        return jsonify({"error": "Not found"}), 404
    if sub.status != 'active':
        return jsonify({"error": "This plan is not active"}), 400
    sub.status = 'cancelled'
    db.session.commit()
    person = _lookup([sub.user_id]).get(sub.user_id) or {}
    _audit("cancel_plan", sub.user_id, person.get("email"), {"plan": _plan_name(sub.plan_code),
                                                            "order_id": sub.order_id})
    return jsonify({"subscription": _subscription_dict(sub, datetime.utcnow())}), 200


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
    code, body = erase_everything(user_id, user, "erase_user")
    return jsonify(body), code


def erase_everything(user_id, user, action):
    """Removes one account and its data from every service (administrator's erasure, or the user's own
    deletion). Returns (http status, body). Payments are kept for accounting, no longer linked to the person."""
    report = {}
    for name, url in (("learning", f"{LEARNING_SVC}/api/learning/user/{user_id}"),
                      ("sessions", f"{ORCHESTRATOR_SVC}/internal/session/user/{user_id}")):
        try:
            res = requests.delete(url, timeout=15, headers=internal_headers())
            report[name] = res.json() if res.status_code == 200 else {"error": res.status_code}
        except requests.RequestException as e:
            return 503, {"error": f"{name} service unavailable; nothing was deleted from the account",
                         "detail": str(e), "report": report}
    from app.models import ClassMessage, ReviewRequest
    threads = [t.id for t in TeacherInquiry.query.filter((TeacherInquiry.student_email == user.get("email")) |
                                                         (TeacherInquiry.student_id == user_id) |
                                                         (TeacherInquiry.teacher_id == user_id)).all()]
    if threads:
        ClassMessage.query.filter(ClassMessage.thread_id.in_(threads)).delete(synchronize_session=False)
    ReviewRequest.query.filter((ReviewRequest.learner_id == user_id) |
                               (ReviewRequest.teacher_id == user_id)).delete(synchronize_session=False)
    TeacherInquiry.query.filter((TeacherInquiry.student_email == user.get("email")) |
                                (TeacherInquiry.student_id == user_id) |
                                (TeacherInquiry.teacher_id == user_id)).delete(synchronize_session=False)
    Classroom.query.filter_by(teacher_id=user_id).delete()
    ScreeningInvite.query.filter((ScreeningInvite.candidate_id == user_id) |
                                 (ScreeningInvite.recruiter_id == user_id)).delete(synchronize_session=False)
    for model, cols in ((Application, ("candidate_id", "recruiter_id")), (Invitation, ("candidate_id", "recruiter_id")),
                        (InterestSignal, ("candidate_id",)), (RecruiterReport, ("reporter_id", "recruiter_id"))):
        model.query.filter(db.or_(*[getattr(model, c) == user_id for c in cols])).delete(synchronize_session=False)
    own = [r.id for r in JobRoleRequirement.query.filter_by(recruiter_id=user_id).all()]
    if own:
        InterestSignal.query.filter(InterestSignal.requirement_id.in_(own)).delete(synchronize_session=False)
        JobRoleRequirement.query.filter(JobRoleRequirement.id.in_(own)).delete(synchronize_session=False)
    UsageEvent.query.filter_by(user_id=user_id).delete()
    Subscription.query.filter_by(user_id=user_id).delete()
    Payment.query.filter_by(user_id=user_id).update({"user_id": "erased"})
    db.session.commit()
    # logged before the account goes: the identity service then removes the email from the log (PDPA)
    _audit(action, user_id, user.get("email"), {"role": user.get("role"),
                                                      "score_records": report.get("learning", {}).get("records"),
                                                      "sessions": report.get("sessions", {}).get("sessions")})
    res = requests.delete(f"{IDENTITY_SVC}/api/auth/admin/users/{user_id}", timeout=15, headers=internal_headers())
    report["account"] = res.json() if res.status_code == 200 else {"error": res.status_code}
    return 200, {"status": "erased", "report": report}


# --- review of AI scores ----------------------------------------------------------------------------------
# Removed for administrators (Dec 2026): checking an answer and its AI score means reading the learner's spoken
# answer, which only the teacher the learner chose should do (ReviewRequest in classroom_routes). The overview
# still shows how many answers wait for a teacher's review, as a count.


# --- classes and messages --------------------------------------------------------------------------------

@admin_bp.route('/classes', methods=['GET'])
@require_roles('Admin')
def classes():
    rooms = Classroom.query.order_by(Classroom.created_at.desc()).all()
    teachers = _lookup(c.teacher_id for c in rooms)
    counts = (_get(f"{IDENTITY_SVC}/api/auth/admin/enrollment-counts") or {}).get("counts", {})
    messages = Counter(i.class_code for i in TeacherInquiry.query.all())
    unanswered = Counter(i.class_code for i in TeacherInquiry.query.filter(TeacherInquiry.reply.is_(None)).all())
    now = datetime.utcnow()
    licensed = {s.user_id for s in Subscription.query.filter(Subscription.plan_code == 'institution',
                                                             Subscription.status == 'active',
                                                             Subscription.period_end > now).all()}
    return jsonify({"classes": [{
        **c.to_dict(),
        "teacher_email": (teachers.get(c.teacher_id) or {}).get("email") or "(deleted user)",
        "teacher_name": (teachers.get(c.teacher_id) or {}).get("full_name"),
        "students": counts.get(c.class_code, 0),
        "messages": messages.get(c.class_code, 0),
        "unanswered": unanswered.get(c.class_code, 0),
        "institution_licence": c.teacher_id in licensed,
    } for c in rooms]}), 200


@admin_bp.route('/classes/<class_code>/students', methods=['GET'])
@require_roles('Admin')
def class_students(class_code):
    code = class_code.strip().upper()
    if not Classroom.query.filter_by(class_code=code).first():
        return jsonify({"error": "Not found"}), 404
    members = (_get(f"{IDENTITY_SVC}/api/auth/class-members/{code}") or {}).get("students", [])
    students = []
    for m in members:
        summary = _get(f"{LEARNING_SVC}/api/learning/user-summary/{m.get('id')}") or {}
        # activity only: levels and scores are seen by the learner and their teacher, not the administrator
        students.append({"id": m.get("id"), "email": m.get("email"), "full_name": m.get("full_name"),
                         "role": m.get("role"), "status": m.get("status"),
                         "total_sessions": summary.get("total_sessions", 0),
                         "pending_review": summary.get("pending_review", 0)})
    return jsonify({"class_code": code, "students": students}), 200


@admin_bp.route('/messages', methods=['GET'])
@require_roles('Admin')
def messages():
    query = TeacherInquiry.query
    status = request.args.get('status')
    if status == 'unanswered':
        query = query.filter(TeacherInquiry.reply.is_(None))
    elif status == 'answered':
        query = query.filter(TeacherInquiry.reply.isnot(None))
    rows = query.order_by(TeacherInquiry.created_at.desc()).limit(300).all()
    teachers = _lookup(i.teacher_id for i in rows)
    names = {c.class_code: c.class_name for c in Classroom.query.all()}
    from app.models import ClassMessage
    counts = dict(db.session.query(ClassMessage.thread_id, db.func.count(ClassMessage.id))
                  .filter(ClassMessage.thread_id.in_([i.id for i in rows] or ["-"])).group_by(ClassMessage.thread_id).all())
    # Conversations are private and encrypted at rest: the administrator sees who talked in which class, when and
    # how much, never what was written (a message becomes visible only when a participant reports it)
    return jsonify({"private": True, "messages": [{
        "id": i.id, "class_code": i.class_code, "class_name": names.get(i.class_code),
        "teacher_email": (teachers.get(i.teacher_id) or {}).get("email"), "student_email": i.student_email,
        "created_at": _iso(i.created_at), "last_message_at": _iso(i.last_message_at or i.created_at),
        "answered": i.reply is not None or i.replied_at is not None, "count": counts.get(i.id, 0)}
        for i in rows]}), 200


# --- question banks and generated questions --------------------------------------------------------------

@admin_bp.route('/questions/banks', methods=['GET'])
@require_roles('Admin')
def question_banks():
    data = _get(f"{ORCHESTRATOR_SVC}/internal/session/banks")
    return (jsonify(data), 200) if data else (jsonify({"error": "Question service unavailable"}), 503)


@admin_bp.route('/questions/recent', methods=['GET'])
@require_roles('Admin')
def recent_questions():
    params = {"limit": request.args.get("limit", 60)}
    if request.args.get("source"):
        params["source"] = request.args["source"]
    data = _get(f"{ORCHESTRATOR_SVC}/internal/session/recent-tasks", params)
    return (jsonify(data), 200) if data else (jsonify({"error": "Question service unavailable"}), 503)



# --- reported messages (safeguarding) --------------------------------------------------------------------------
# A conversation's text is visible to an administrator only for a message a participant reported, one message at a
# time, and each opening is written to the audit log (who, when, which message). hosting/ADMIN_PRIVACY.md

@admin_bp.route('/message-reports', methods=['GET'])
@require_roles('Admin')
def message_reports():
    rows = (MessageReport.query.order_by((MessageReport.status != 'open'), MessageReport.created_at.desc())
            .limit(200).all())
    people_ = _lookup([r.reporter_id for r in rows] + [r.reported_id for r in rows])
    who = lambda i: {"id": i, "email": (people_.get(i) or {}).get("email"),  # noqa: E731
                     "name": (people_.get(i) or {}).get("full_name"), "role": (people_.get(i) or {}).get("role")}
    return jsonify({"reports": [{**r.to_dict(), "reporter": who(r.reporter_id), "reported": who(r.reported_id)}
                                for r in rows],
                    "open": MessageReport.query.filter_by(status='open').count()}), 200


@admin_bp.route('/message-reports/<report_id>/message', methods=['GET'])
@require_roles('Admin')
def reported_message(report_id):
    """The reported message only (and the reporter's comment). Logged every time it is opened."""
    r = MessageReport.query.get(report_id)
    m = ClassMessage.query.get(r.message_id) if r else None
    if not r or not m:
        return jsonify({"error": "Not found"}), 404
    _audit("open_reported_message", r.reported_id, None, {"report": r.id, "reason": r.reason})
    return jsonify({"report": r.to_dict(), "detail": r.detail,
                    "message": {"body": m.body, "created_at": _iso(m.created_at), "sender_role": m.sender_role,
                                "deleted_by_sender": m.deleted_at is not None}}), 200


@admin_bp.route('/message-reports/<report_id>', methods=['POST'])
@require_roles('Admin')
def resolve_message_report(report_id):
    r = MessageReport.query.get(report_id)
    if not r:
        return jsonify({"error": "Not found"}), 404
    status = (request.get_json() or {}).get('status')
    if status not in ('dismissed', 'upheld'):
        return jsonify({"error": "status must be dismissed or upheld"}), 400
    r.status, r.resolved_at, r.resolved_by = status, datetime.utcnow(), request.user.get('user_id')
    db.session.commit()
    _audit(f"message_report_{status}", r.reported_id, None, {"report": r.id, "reason": r.reason})
    return jsonify({"report": r.to_dict()}), 200
