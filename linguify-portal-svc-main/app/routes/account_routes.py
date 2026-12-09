"""The signed-in user's own data rights (every role).

  GET  /api/portal/account/export   "Download my data": one JSON file with what every service holds about the user
                                    (right of access and data portability: Sri Lanka PDPA No. 9 of 2022, GDPR
                                    art. 15 and 20)
  POST /api/portal/account/delete   delete my account and data: password and the word DELETE; administrators are
                                    removed on the server. Uses the same erasure as the admin console.
"""
import json
import os
from datetime import datetime

import requests
from flask import Blueprint, Response, jsonify, request

from app.billing.models import Payment, Subscription, UsageEvent
from app.models import (Application, Classroom, Invitation, InterestSignal, JobRoleRequirement, RecruiterReport,
                        ScreeningInvite, TeacherInquiry)
from app.utils.auth_check import internal_headers, validate_token

account_bp = Blueprint('portal_account', __name__, url_prefix='/api/portal/account')
IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")
LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")
ORCHESTRATOR_SVC = os.getenv("ORCHESTRATOR_SVC_URL", "http://127.0.0.1:5002")


def _get(url):
    try:
        res = requests.get(url, timeout=30, headers=internal_headers())
        return res.json() if res.status_code == 200 else {"unavailable": res.status_code}
    except (requests.RequestException, ValueError) as e:
        return {"unavailable": str(e)}


def _rows(q):
    out = []
    for r in q:
        d = r.to_dict() if hasattr(r, "to_dict") else {c.name: getattr(r, c.name) for c in r.__table__.columns}
        out.append({k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in d.items()})
    return out


@account_bp.route('/export', methods=['GET'])
@validate_token
def export():
    uid = request.user.get('user_id')
    identity = _get(f"{IDENTITY_SVC}/api/auth/internal/export/{uid}")
    if "account" not in identity:
        return jsonify({"error": "Your data could not be collected right now. Please try again."}), 503
    email = identity["account"].get("email")
    data = {
        "about": "Your Linguify data, collected from every service on request (right of access and data "
                 "portability). Keep this file safe: it contains your answers and personal details.",
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "identity": identity,
        "learning": _get(f"{LEARNING_SVC}/api/learning/internal/export/{uid}"),
        "assessment_sessions": _get(f"{ORCHESTRATOR_SVC}/internal/session/user/{uid}"),
        "portal": {
            "classes_taught": _rows(Classroom.query.filter_by(teacher_id=uid).all()),
            "messages": _rows(TeacherInquiry.query.filter((TeacherInquiry.student_email == email) |
                                                          (TeacherInquiry.teacher_id == uid)).all()),
            "screening_tasks": _rows(ScreeningInvite.query.filter((ScreeningInvite.candidate_id == uid) |
                                                                  (ScreeningInvite.recruiter_id == uid)).all()),
            "recruiter_requests": _rows(Invitation.query.filter((Invitation.candidate_id == uid) |
                                                                (Invitation.recruiter_id == uid)).all()),
            "applications": _rows(Application.query.filter((Application.candidate_id == uid) |
                                                           (Application.recruiter_id == uid)).all()),
            "interest_signals": _rows(InterestSignal.query.filter_by(candidate_id=uid).all()),
            "role_requirements": _rows(JobRoleRequirement.query.filter_by(recruiter_id=uid).all()),
            "reports_made": _rows(RecruiterReport.query.filter_by(reporter_id=uid).all()),
            "plans": _rows(Subscription.query.filter_by(user_id=uid).all()),
            "payments": _rows(Payment.query.filter_by(user_id=uid).all()),
            "usage": _rows(UsageEvent.query.filter_by(user_id=uid).all()),
        },
    }
    body = json.dumps(data, ensure_ascii=False, indent=2, default=str)
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": f'attachment; filename="linguify-my-data-{datetime.utcnow():%Y-%m-%d}.json"',
                             "Cache-Control": "no-store"})


@account_bp.route('/delete', methods=['POST'])
@validate_token
def delete_account():
    from app.routes.admin_routes import erase_everything
    uid = request.user.get('user_id')
    data = request.get_json() or {}
    if (data.get('confirm') or '').strip().upper() != 'DELETE':
        return jsonify({"error": "Type DELETE to confirm.", "field": "confirm"}), 400
    try:
        res = requests.post(f"{IDENTITY_SVC}/api/auth/internal/verify-password", timeout=10,
                            headers=internal_headers(), json={"user_id": uid, "password": data.get('password') or ''})
        ok = res.status_code == 200 and res.json().get("ok")
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Please try again in a moment."}), 503
    if not ok:
        return jsonify({"error": "Your password is not correct.", "field": "password"}), 400
    user = _get(f"{IDENTITY_SVC}/api/auth/user/{uid}")
    if not user or "unavailable" in user:
        return jsonify({"error": "Not found"}), 404
    if user.get("role") == "Admin":
        return jsonify({"error": "Administrator accounts are removed on the server."}), 400
    code, body = erase_everything(uid, user, "self_erase")
    return jsonify(body), code


def notify(user_id, kind, subject, lines, path=None, button=None):
    """Asks the identity service to e-mail a user; it is sent only if they want this kind of e-mail. Runs in the
    background, so it never slows or blocks the action that caused it (a batch of screening tasks, for example)."""
    import threading
    headers = internal_headers()
    body = {"user_id": user_id, "kind": kind, "subject": subject, "lines": lines, "path": path, "button": button}

    def send():
        try:
            requests.post(f"{IDENTITY_SVC}/api/auth/internal/notify", timeout=30, headers=headers, json=body)
        except requests.RequestException:
            pass
    threading.Thread(target=send, daemon=True).start()


def notice(user_id=None, kind="account", title="Linguify", body=None, path=None, email=None):
    """Adds an in-app notice (the bell) without e-mail. The user can be given by id or, when only the e-mail is
    known (teacher messages), by e-mail. Runs in the background, like notify()."""
    import threading
    headers = internal_headers()

    def send():
        try:
            uid = user_id
            if not uid and email:
                res = requests.get(f"{IDENTITY_SVC}/api/auth/admin/users", params={"q": email, "per_page": 5},
                                   timeout=10, headers=headers)
                uid = next((u.get("id") for u in (res.json().get("users") or []) if u.get("email") == email), None)                     if res.status_code == 200 else None
            if uid:
                requests.post(f"{IDENTITY_SVC}/api/auth/internal/notice", timeout=15, headers=headers,
                              json={"user_id": uid, "kind": kind, "title": title, "body": body, "path": path})
        except requests.RequestException:
            pass
    threading.Thread(target=send, daemon=True).start()
