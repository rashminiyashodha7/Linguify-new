"""A learner's score history and session reports, as recruiters and the learner's profile link may see them.

Recruiter  GET /api/portal/recruiter/candidate/<id>/history                     charts and every session's scores
           GET /api/portal/recruiter/candidate/<id>/sessions/<sid>/report       one session in full
           GET /api/portal/recruiter/candidate/<id>/sessions/<sid>/report.pdf
           GET /api/portal/recruiter/candidate/<id>/report.pdf?track=           the full progress report
Public     GET /api/portal/public/profile/<token>/history
           GET /api/portal/public/profile/<token>/sessions/<sid>/report(.pdf)
           GET /api/portal/public/profile/<token>/report.pdf?track=

Consent, checked here on every call:
  - recruiters: only learners who chose to be visible to recruiters (S9), as for the rest of the candidate view;
    opening the history counts as opening the candidate (a re-opening is not charged again).
  - the link: only while it is active, with the learner's settings (name, workplace track, criteria).
  - the answers themselves (questions, transcripts, corrections) only when the learner turned on "show my full
    session reports" (share setting show_sessions, off by default). Without it the scores are shown and the PDF
    is a scores-only report.
The learning service applies the report window (answers of the last two years) and the PDF limit.
"""
import os

import requests
from flask import Blueprint, Response, jsonify, request

from app.billing.entitlements import consume
from app.services import access, people
from app.utils.auth_check import internal_headers, require_roles, _decode

IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")
LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")
LEARNERS = ('University Student', 'Working Professional')  # school students are never shown (S9)

history_bp = Blueprint('candidate_history', __name__, url_prefix='/api/portal')

NOT_SHARED = "The learner has not shared their full session reports."


def _get(url, params=None):
    try:
        res = requests.get(url, timeout=60, headers=internal_headers(), params=params)
    except requests.RequestException:
        return None
    return res


def _json(url, params=None):
    res = _get(url, params)
    try:
        return res.json() if res is not None and res.status_code == 200 else None
    except ValueError:
        return None


def _initials(name):
    parts = [p for p in str(name or "").split() if p]
    return " ".join(p[0].upper() + "." for p in parts) or "Linguify learner"


def _pass_pdf(res):
    """Relays the learning service's PDF (or its error)."""
    if res is None:
        return jsonify({"error": "The report service is not available."}), 503
    if res.status_code != 200:
        try:
            return jsonify(res.json()), res.status_code
        except ValueError:
            return jsonify({"error": "The report could not be made."}), res.status_code
    return Response(res.content, mimetype="application/pdf",
                    headers={"Content-Disposition": res.headers.get("Content-Disposition", "attachment"),
                             "Cache-Control": "no-store"})


def _filter(history, allow_workplace=True, allow_criteria=True, allow_sessions=True):
    """The history with what the learner did not share taken out."""
    tracks = {t: dict(b) for t, b in (history.get("tracks") or {}).items() if allow_workplace or t != "workplace"}
    if not allow_criteria:
        for b in tracks.values():
            b["criteria"], b["weakest_criterion"] = None, None
            b["history"] = [{k: v for k, v in r.items() if k not in ("criteria", "weaknesses")} for r in b["history"]]
    if not allow_sessions:
        for b in tracks.values():
            b["history"] = [{**r, "detail_available": False} for r in b["history"]]
    default = history.get("default_track")
    if default not in tracks:
        default = next(iter(tracks), None)
    return {"tracks": tracks, "default_track": default, "sessions_shared": bool(allow_sessions),
            "report_window_days": history.get("report_window_days"),
            "pdf_max_sessions": history.get("pdf_max_sessions")}


def _session_track(user_id, session_id):
    rep = _json(f"{LEARNING_SVC}/api/learning/internal/report/{user_id}/{session_id}")
    return rep, (rep or {}).get("track")


# --- recruiters -------------------------------------------------------------------------------------------------

def _recipient(recruiter):
    org = (recruiter or {}).get("organisation") or {}
    name = (recruiter or {}).get("full_name") or "A recruiter"
    return f"{name} ({org['name']})" if org.get("name") else name


def _candidate():
    """The candidate behind the URL, if this recruiter may reach them (opted-in pool for a verified organisation,
    or an applicant), after charging (or re-using) the recruiter's candidate view."""
    user_id = request.view_args.get('user_id')
    recruiter = people.user(request.user.get('user_id')) or {}
    verified = bool((recruiter.get("organisation") or {}).get("verified"))
    user = access.can_reach(request.user.get('user_id'), user_id, pool=verified)
    if not user or user.get("role") not in LEARNERS:
        return None, (jsonify({"error": "Candidate not found"}), 404)
    user["_recruiter"] = recruiter
    allowed, ent = consume(request.user.get('user_id'), request.user.get('role'), 'candidate_view', ref=user_id)
    if not allowed:
        return None, (jsonify({"error": "You have used this month's candidate views. Upgrade to Recruiter Pro for "
                                        "more.", "entitlement": ent}), 402)
    return user, None


@history_bp.route('/recruiter/candidate/<user_id>/history', methods=['GET'])
@require_roles('Recruiter')
def recruiter_history(user_id):
    user, err = _candidate()
    if err:
        return err
    history = _json(f"{LEARNING_SVC}/api/learning/internal/history/{user_id}", {"focus": user.get("focus")})
    if history is None:
        return jsonify({"error": "The history is not available right now."}), 503
    return jsonify({"user_id": user_id, "name": user.get("full_name") or "Candidate",
                    **_filter(history, allow_sessions=access.reports_allowed(request.user.get('user_id'), user)),
                    "contact": access.contact_of(request.user.get('user_id'), user)}), 200


@history_bp.route('/recruiter/candidate/<user_id>/sessions/<session_id>/report', methods=['GET'])
@require_roles('Recruiter')
def recruiter_session_report(user_id, session_id):
    user, err = _candidate()
    if err:
        return err
    if not access.reports_allowed(request.user.get('user_id'), user):
        return jsonify({"error": NOT_SHARED}), 403
    rep = _json(f"{LEARNING_SVC}/api/learning/internal/report/{user_id}/{session_id}")
    return (jsonify(rep), 200) if rep else (jsonify({"error": "Not found"}), 404)


@history_bp.route('/recruiter/candidate/<user_id>/sessions/<session_id>/report.pdf', methods=['GET'])
@require_roles('Recruiter')
def recruiter_session_pdf(user_id, session_id):
    user, err = _candidate()
    if err:
        return err
    if not access.reports_allowed(request.user.get('user_id'), user):
        return jsonify({"error": NOT_SHARED}), 403
    return _pass_pdf(_get(f"{LEARNING_SVC}/api/learning/internal/report/{user_id}/{session_id}",
                          {"format": "pdf", "name": user.get("full_name") or "Candidate",
                           "recipient": _recipient(user["_recruiter"])}))


@history_bp.route('/recruiter/candidate/<user_id>/report.pdf', methods=['GET'])
@require_roles('Recruiter')
def recruiter_full_pdf(user_id):
    user, err = _candidate()
    if err:
        return err
    return _pass_pdf(_get(f"{LEARNING_SVC}/api/learning/internal/full-report/{user_id}",
                          {"track": request.args.get('track') or "", "name": user.get("full_name") or "Candidate",
                           "details": "1" if access.reports_allowed(request.user.get('user_id'), user) else "0",
                           "recipient": _recipient(user["_recruiter"])}))


# --- the learner's profile link (no sign-in) --------------------------------------------------------------------

def _link_user(token, what=None):
    viewer = (_decode() or {}).get('user_id')
    user = people.by_share(token, what=what, viewer=viewer)
    if not user:
        return None, None, (jsonify({"error": "This profile link is not active."}), 404)
    return user, user.get("share_settings") or {}, None


def _link_recipient(user):
    """Whom a PDF made through a link is for: the signed-in recruiter, else the link's purpose."""
    viewer = (_decode() or {}).get('user_id')
    if viewer:
        return _recipient(people.user(viewer))
    grant = user.get("grant") or {}
    return f"the holder of a link shared with {grant['audience']}" if grant.get("audience") else         "the holder of the learner's share link"


def _link_name(user, settings):
    return user.get("full_name") if settings.get("show_name") else _initials(user.get("full_name"))


@history_bp.route('/public/profile/<token>/history', methods=['GET'])
def public_history(token):
    user, settings, err = _link_user(token, 'history')
    if err:
        return err
    history = _json(f"{LEARNING_SVC}/api/learning/internal/history/{user['id']}", {"focus": user.get("focus")})
    if history is None:
        return jsonify({"error": "The history is not available right now."}), 503
    return jsonify(_filter(history, allow_workplace=bool(settings.get("show_workplace")),
                           allow_criteria=bool(settings.get("show_criteria")),
                           allow_sessions=bool(settings.get("show_sessions")))), 200


def _public_session_allowed(user, settings, session_id):
    if not settings.get("show_sessions"):
        return None, (jsonify({"error": NOT_SHARED}), 403)
    rep, track = _session_track(user["id"], session_id)
    if not rep or (track == "workplace" and not settings.get("show_workplace")):
        return None, (jsonify({"error": "Not found"}), 404)
    return rep, None


@history_bp.route('/public/profile/<token>/sessions/<session_id>/report', methods=['GET'])
def public_session_report(token, session_id):
    user, settings, err = _link_user(token, 'session')
    if err:
        return err
    rep, err = _public_session_allowed(user, settings, session_id)
    return err or (jsonify(rep), 200)


@history_bp.route('/public/profile/<token>/sessions/<session_id>/report.pdf', methods=['GET'])
def public_session_pdf(token, session_id):
    user, settings, err = _link_user(token, 'pdf')
    if err:
        return err
    _, err = _public_session_allowed(user, settings, session_id)
    if err:
        return err
    return _pass_pdf(_get(f"{LEARNING_SVC}/api/learning/internal/report/{user['id']}/{session_id}",
                          {"format": "pdf", "name": _link_name(user, settings), "recipient": _link_recipient(user)}))


@history_bp.route('/public/profile/<token>/report.pdf', methods=['GET'])
def public_full_pdf(token):
    user, settings, err = _link_user(token, 'pdf')
    if err:
        return err
    track = request.args.get('track') or ""
    if track == "workplace" and not settings.get("show_workplace"):
        return jsonify({"error": "Not found"}), 404
    if not track and not settings.get("show_workplace"):
        track = "general"
    return _pass_pdf(_get(f"{LEARNING_SVC}/api/learning/internal/full-report/{user['id']}",
                          {"track": track, "name": _link_name(user, settings),
                           "details": "1" if settings.get("show_sessions") else "0",
                           "criteria": "1" if settings.get("show_criteria") else "0",
                           "recipient": _link_recipient(user)}))
