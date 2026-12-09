"""Role-specific screening tasks, and the learner's public profile link.

Recruiter  POST   /api/portal/recruiter/screenings            send a screening task to a visible candidate
           GET    /api/portal/recruiter/screenings            the recruiter's tasks, with results when completed
           DELETE /api/portal/recruiter/screenings/<id>       withdraw a task not started yet
Learner    GET    /api/portal/student/screenings              tasks sent to me
           POST   /api/portal/student/screenings/<id>/decline
Services   GET    /internal/screening/<id>?user_id=           the task, for the orchestrator (only the invitee)
           POST   /internal/screening/<id>/session            links the assessment session (task started)
Public     GET    /api/portal/public/profile/<token>          a learner's shared speaking profile (opt-in link)

A screening task is a workplace-track assessment whose questions are generated for the job (role title and job
description) and pass the same gates. The recruiter's plan pays for it ("screening"); the learner's allowance is
not used. Starting it is the learner's agreement to share that assessment's results with this recruiter.
"""
import os
import uuid
from datetime import datetime, timedelta

import requests
from flask import Blueprint, jsonify, request

from app.billing.entitlements import consume
from app.models import ScreeningInvite, db
from app.services import workplace_match as wm
from app.services import access, people
from app.utils.auth_check import internal_headers, internal_only, require_roles, _decode

IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")
LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")
INVITE_DAYS = 14
LEARNERS = ('School Student', 'University Student', 'Working Professional')

screening_bp = Blueprint('screening', __name__, url_prefix='/api/portal')
internal_screening_bp = Blueprint('internal_screening', __name__, url_prefix='/internal/screening')
public_bp = Blueprint('public_profile', __name__, url_prefix='/api/portal/public')


def _get(url, params=None):
    try:
        res = requests.get(url, timeout=10, headers=internal_headers(), params=params)
        return res.json() if res.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


def _user(user_id):
    return _get(f"{IDENTITY_SVC}/api/auth/user/{user_id}")


def _mask(email):
    name, _, domain = str(email or "").partition("@")
    return f"{name[:2]}{'*' * max(1, len(name) - 2)}@{domain}" if domain else "Candidate"


def _refresh(invite):
    """A started task becomes completed once the learner has answered all three parts."""
    if invite.status == 'invited' and invite.expires_at and invite.expires_at < datetime.utcnow():
        invite.status = 'expired'
        db.session.commit()
    if invite.status == 'started' and invite.session_id:
        result = _get(f"{LEARNING_SVC}/api/learning/session-result/{invite.session_id}",
                      {"user_id": invite.candidate_id})
        if result and result.get("complete"):
            invite.status, invite.result, invite.completed_at = 'completed', result, datetime.utcnow()
            db.session.commit()
    if invite.status == 'completed' and not invite.completion_notified:
        invite.completion_notified = True
        db.session.commit()
        _completed_notices(invite)
    return invite


def _org_name(recruiter_id):
    u = _user(recruiter_id) or {}
    return (u.get("organisation") or {}).get("name") or u.get("full_name") or "the recruiter"


def _completed_notices(invite):
    """Both sides are told once a screening task has been answered in full."""
    from app.routes.account_routes import notify
    org = _org_name(invite.recruiter_id)
    cand = _user(invite.candidate_id) or {}
    notify(invite.candidate_id, "request_responses", f"Your screening task for {invite.role_title} was submitted",
           [f"Your answers for the role {invite.role_title} have been sent to {org}.",
            "You will be told here and by e-mail when they decide. Your own report and coaching are on your "
            "dashboard."], "/dashboard#screening", "See my screening tasks")
    notify(invite.recruiter_id, "request_responses",
           f"{cand.get('full_name') or 'A candidate'} completed the screening task for {invite.role_title}",
           ["The results are ready in Screening tasks. Decide whether the profile matches the role; the "
            "candidate is told your decision."], "/portal?tab=screenings", "Review the results")


# --- recruiter --------------------------------------------------------------------------------------------------

def create_invite(recruiter_id, role, data, state=None):
    """One screening task, with every check (recruiter trust, the learner's consent, limits). Returns
    (http status, body). Used for one candidate and for a batch."""
    state = state or people.recruiter_state(recruiter_id)
    if not state["can_contact"]:
        return 403, {"error": people.BLOCK_MESSAGES[state["blocked_reason"]], "code": state["blocked_reason"]}
    candidate_id = (data.get('candidate_id') or '').strip()
    role_title = (data.get('role_title') or '').strip()[:120]
    if not candidate_id or not role_title:
        return 400, {"error": "candidate_id and role_title are required"}
    required = (data.get('required_level') or '').strip().upper() or None
    if required and required not in wm.LEVELS:
        return 400, {"error": "required_level must be a CEFR level"}
    # adult learners only, who opted in, applied with a link or answered one of this recruiter's cards (S9)
    if not access.can_reach(recruiter_id, candidate_id):
        return 404, {"error": "Candidate not found"}
    open_one = ScreeningInvite.query.filter(ScreeningInvite.recruiter_id == recruiter_id,
                                            ScreeningInvite.candidate_id == candidate_id,
                                            ScreeningInvite.role_title == role_title,
                                            ScreeningInvite.status.in_(('invited', 'started'))).first()
    if open_one:
        return 409, {"error": "This candidate already has an open screening task for this role.",
                     "invite": open_one.to_dict()}
    if people.learner_inbox_full(candidate_id):
        return 429, {"error": "This learner has received the most invitations allowed this week. Try again later."}
    invite = ScreeningInvite(id=str(uuid.uuid4()), recruiter_id=recruiter_id, candidate_id=candidate_id, role_title=role_title,
                             job_description=(data.get('job_description') or '').strip()[:2000] or None,
                             competencies=wm.valid(data.get('competencies')), required_level=required,
                             message=(data.get('message') or '').strip()[:500] or None,
                             expires_at=datetime.utcnow() + timedelta(days=INVITE_DAYS))
    allowed, ent = consume(recruiter_id, role, 'screening', ref=invite.id)
    if not allowed:
        return 402, {"error": "You have used this month's screening tasks. Upgrade to Recruiter Pro for more.",
                     "entitlement": ent}
    db.session.add(invite)
    db.session.commit()
    from app.routes.account_routes import notify
    org = (state.get("organisation") or {}).get("name") or state.get("name") or "A recruiter"
    notify(candidate_id, "recruiter_requests", f"Screening task from {org}: {role_title}",
           [f"{org} sent you a short speaking task for the role {role_title}.",
            "Starting it shares that assessment's results with them. Check the organization before you start."],
           "/dashboard", "Open Linguify")
    state["invites_today"] += 1
    if state["invites_today"] >= people.INVITES_PER_DAY:
        state["can_contact"], state["blocked_reason"] = False, "daily_limit"
    return 201, {"invite": invite.to_dict(), "entitlement": ent}


@screening_bp.route('/recruiter/screenings', methods=['POST'])
@require_roles('Recruiter')
def create_screening():
    code, body = create_invite(request.user.get('user_id'), request.user.get('role'), request.get_json() or {})
    return jsonify(body), code


@screening_bp.route('/recruiter/screenings', methods=['GET'])
@require_roles('Recruiter')
def list_screenings():
    rows = ScreeningInvite.query.filter_by(recruiter_id=request.user.get('user_id')) \
        .order_by(ScreeningInvite.created_at.desc()).limit(100).all()
    out = []
    for inv in rows:
        _refresh(inv)
        cand = _user(inv.candidate_id) or {}
        item = {**inv.to_dict(), "candidate_id": inv.candidate_id,
                "candidate_name": cand.get("full_name") or "Candidate", "candidate_email": _mask(cand.get("email"))}
        if inv.status == 'completed' and inv.result:
            item["result"] = inv.result
            item["competency_match"] = wm.competency_match(
                {"competencies": inv.result.get("competencies", [])}, inv.required_level, inv.competencies)
        out.append(item)
    return jsonify({"screenings": out, "notice": wm.NOTICE}), 200


@screening_bp.route('/recruiter/screenings/<invite_id>', methods=['DELETE'])
@require_roles('Recruiter')
def cancel_screening(invite_id):
    inv = ScreeningInvite.query.filter_by(id=invite_id, recruiter_id=request.user.get('user_id')).first()
    if not inv:
        return jsonify({"error": "Not found"}), 404
    if inv.status != 'invited':
        return jsonify({"error": "Only a task that has not been started can be withdrawn."}), 409
    inv.status = 'cancelled'
    db.session.commit()
    return jsonify({"invite": inv.to_dict()}), 200


DECISIONS = ("matched", "not_matched")


@screening_bp.route('/recruiter/screenings/<invite_id>/decision', methods=['POST'])
@require_roles('Recruiter')
def decide_screening(invite_id):
    """After reviewing a completed task the recruiter records whether the profile matches the role; the learner
    is told in the app and by e-mail (with the recruiter's optional note)."""
    inv = ScreeningInvite.query.filter_by(id=invite_id, recruiter_id=request.user.get('user_id')).first()
    if not inv:
        return jsonify({"error": "Not found"}), 404
    _refresh(inv)
    if inv.status != 'completed':
        return jsonify({"error": "A decision can be recorded once the candidate has completed the task."}), 409
    data = request.get_json() or {}
    decision = data.get('decision')
    if decision not in DECISIONS:
        return jsonify({"error": "decision must be matched or not_matched"}), 400
    first = inv.decision is None
    inv.decision, inv.decided_at = decision, datetime.utcnow()
    inv.decision_note = (data.get('note') or '').strip()[:1000] or None
    db.session.commit()
    from app.routes.account_routes import notify
    org = _org_name(inv.recruiter_id)
    if decision == 'matched':
        subject = f"Good news: {org} says your profile matches {inv.role_title}"
        lines = [f"{org} reviewed your screening task for {inv.role_title} and decided that your spoken English "
                 "matches the role.", "They may contact you about the next step of their hiring process."]
    else:
        subject = f"Update on your screening task for {inv.role_title}"
        lines = [f"{org} reviewed your screening task for {inv.role_title} and decided not to continue with your "
                 "profile for this role.", "Your report shows what to practise next; other roles may fit you now."]
    if inv.decision_note:
        lines.append(f"Note from {org}: {inv.decision_note}")
    notify(inv.candidate_id, "request_responses", subject if first else f"Updated: {subject}", lines,
           "/dashboard#screening", "Open Linguify")
    return jsonify({"invite": inv.to_dict()}), 200


# --- learner ----------------------------------------------------------------------------------------------------

@screening_bp.route('/student/screenings', methods=['GET'])
@require_roles(*LEARNERS)
def my_screenings():
    rows = ScreeningInvite.query.filter_by(candidate_id=request.user.get('user_id')) \
        .filter(ScreeningInvite.status != 'cancelled').order_by(ScreeningInvite.created_at.desc()).limit(50).all()
    out = []
    recruiters = people.users([inv.recruiter_id for inv in rows])
    for inv in rows:
        _refresh(inv)
        r = people.recruiter_public(recruiters.get(inv.recruiter_id))
        # the learner sees who is asking: the organisation and whether an administrator verified it
        out.append({**inv.to_dict(), "recruiter_id": inv.recruiter_id, "recruiter_name": r["name"], "recruiter": r})
    return jsonify({"screenings": out}), 200


@screening_bp.route('/student/screenings/<invite_id>/decline', methods=['POST'])
@require_roles(*LEARNERS)
def decline_screening(invite_id):
    inv = ScreeningInvite.query.filter_by(id=invite_id, candidate_id=request.user.get('user_id')).first()
    if not inv:
        return jsonify({"error": "Not found"}), 404
    if inv.status != 'invited':
        return jsonify({"error": "This task can no longer be declined."}), 409
    inv.status = 'declined'
    db.session.commit()
    return jsonify({"invite": inv.to_dict()}), 200


# --- services ---------------------------------------------------------------------------------------------------

@internal_screening_bp.route('/<invite_id>', methods=['GET'])
@internal_only
def internal_invite(invite_id):
    inv = ScreeningInvite.query.filter_by(id=invite_id, candidate_id=request.args.get('user_id')).first()
    if not inv:
        return jsonify({"error": "Not found"}), 404
    _refresh(inv)
    if inv.status not in ('invited', 'started'):
        return jsonify({"error": "Closed", "status": inv.status}), 404
    return jsonify(inv.to_dict()), 200


@internal_screening_bp.route('/<invite_id>/session', methods=['POST'])
@internal_only
def internal_link_session(invite_id):
    data = request.get_json() or {}
    inv = ScreeningInvite.query.filter_by(id=invite_id, candidate_id=data.get('user_id')).first()
    if not inv or inv.status != 'invited':
        return jsonify({"error": "Not found"}), 404
    inv.status, inv.session_id, inv.started_at = 'started', data.get('session_id'), datetime.utcnow()
    db.session.commit()
    from app.routes.account_routes import notice
    cand = _user(inv.candidate_id) or {}
    notice(inv.recruiter_id, "request_responses",
           f"{cand.get('full_name') or 'A candidate'} started the screening task for {inv.role_title}",
           "You will be told when all three parts are answered.", "/portal?tab=screenings")
    return jsonify({"invite": inv.to_dict()}), 200


# --- public profile link ----------------------------------------------------------------------------------------

def _initials(name):
    parts = [p for p in str(name or "").split() if p]
    return " ".join(p[0].upper() + "." for p in parts) or "Linguify learner"


@public_bp.route('/profile/<token>', methods=['GET'])
def public_profile(token):
    """What a learner chose to share through their link. No e-mail address and no answers; the scores are
    labelled as estimates aligned with IELTS or CEFR, not official results."""
    viewer = (_decode() or {}).get('user_id')  # a signed-in recruiter is named in the learner's access log
    user = _get(f"{IDENTITY_SVC}/api/auth/users/by-share/{token}", {"what": "profile", "viewer": viewer})
    if not user:
        return jsonify({"error": "This profile link is not active."}), 404
    settings = user.get("share_settings") or {}
    profile = _get(f"{LEARNING_SVC}/api/learning/workplace-profile/{user['id']}") or {}
    general = profile.get("general")
    out = {
        "name": user.get("full_name") if settings.get("show_name") else _initials(user.get("full_name")),
        "category": user.get("role"), "country": user.get("country"),
        "pathway": (general or {}).get("pathway") or user.get("pathway"),
        "general": None, "workplace": None, "competencies": [],
        "share": user.get("grant"),  # purpose of this link: CV / LinkedIn, or one application (and its end)
        "sessions_shared": bool(settings.get("show_sessions")),
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "statement": ("Speaking level assessed by Linguify from timed, recorded speaking assessments, scored on "
                      "fluency and coherence, lexical resource and grammar against the published CEFR and IELTS "
                      "Speaking descriptors (pronunciation is assessed separately). A Linguify speaking credential; "
                      "results can be reviewed by a qualified teacher."),
    }
    if general:
        out["general"] = {k: general.get(k) for k in ("level", "score", "sessions", "last_assessed", "spread")}
        if settings.get("show_criteria"):
            out["general"]["criteria"] = general.get("criteria")
    if settings.get("show_workplace") and profile.get("workplace"):
        out["workplace"] = {k: profile["workplace"].get(k) for k in ("level", "score", "sessions", "last_assessed")}
        out["competencies"] = [{**c, "label": wm.COMPETENCIES.get(c["key"], {}).get("label", c["key"]),
                                "cefr_scale": wm.COMPETENCIES.get(c["key"], {}).get("cefr_scale")}
                               for c in profile.get("competencies", [])]
        out["delivery"] = profile.get("delivery", [])
    return jsonify(out), 200
