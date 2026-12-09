import json
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, Response
from app.models import db, Progress, Roadmap, LevelEvent, Credential
from app.services.roadmap_service import RoadmapService
from app.services import analytics_service as an
from app.services import workplace as wpl
from app.services import reports
from sqlalchemy import func
from app.utils.auth_check import validate_token, internal_only, internal_headers
import os
import requests

IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")


def _notice(user_id, kind, title, body=None, path=None):
    """An in-app notice for the learner (the bell), sent in the background so it never slows the request."""
    import threading
    headers = internal_headers()

    def send():
        try:
            requests.post(f"{IDENTITY_SVC}/api/auth/internal/notice", timeout=15, headers=headers,
                          json={"user_id": user_id, "kind": kind, "title": title, "body": body, "path": path})
        except requests.RequestException:
            pass
    threading.Thread(target=send, daemon=True).start()


def _identity_user(user_id):
    """The learner's identity record (goal, target level and date, category), or {} when unavailable."""
    try:
        res = requests.get(f"{IDENTITY_SVC}/api/auth/user/{user_id}", timeout=5, headers=internal_headers())
        return res.json() if res.status_code == 200 else {}
    except (requests.RequestException, ValueError):
        return {}


def round_ielts_score(average):
    """Rounds an average score to the nearest half-band according to IELTS standards."""
    return an.round_half_band(average)

learning_bp = Blueprint('learning', __name__)
roadmap_svc = RoadmapService()


@learning_bp.route('/update-progress', methods=['POST'])
@internal_only  # Fix (D02): only the assessment service may store scores
def update_progress():
    """Called by Assessment Svc (5003) after AI Audit"""
    data = request.get_json() or {}
    user_id = data.get('user_id')
    score = data.get('score', 0)
    pathway = data.get('pathway', 'CEFR')
    weakness = data.get('weakness', 'General Fluency')
    session_id = data.get('session_id')
    part = data.get('part')

    # Fix (D07): reject scores outside the pathway scale
    try:
        score = float(score)
    except (TypeError, ValueError):
        return jsonify({"error": "score must be a number"}), 400
    upper = 9.0 if str(pathway).upper() == 'IELTS' else 100.0
    if not user_id or not session_id or not 0 <= score <= upper:
        return jsonify({"error": "Invalid progress record"}), 400

    # Fix (D04): the assessment service retries, so a repeated post must not duplicate a part
    if part and Progress.query.filter_by(session_id=session_id, part=part).first():
        return jsonify({"status": "success", "message": "Already recorded"}), 200

    # 1. Save the full score record (S6)
    db.session.add(Progress(
        user_id=user_id, score=score, pathway=pathway, weakness=str(weakness), session_id=session_id, part=part,
        criteria=data.get('criteria'), metrics=data.get('metrics'), question=data.get('question'),
        transcript=data.get('transcript'), feedback=data.get('feedback'), next_step=data.get('next_step'),
        flags=data.get('flags') or [], audit=data.get('audit'), score_spread=data.get('score_spread'),
        needs_review=bool(data.get('needs_review')), coaching=data.get('coaching')))
    db.session.flush()

    # 2. Update the roadmap from the recent record, not from this one answer. It is refreshed once per
    # assessment (when Part 3 is stored, or for a learner who has no roadmap yet), not after every part:
    # FR8 asks for a plan after each assessment, and this saves two language-model calls per assessment.
    track = (data.get('audit') or {}).get('track') if isinstance(data.get('audit'), dict) else None
    if part in (None, "part_3") and track != "workplace":
        _record_level_events(user_id, session_id)
    if part in (None, "part_3"):
        _notice(user_id, "results", "Your assessment report is ready",
                "See your level, what each score means and what to practise next.", f"/report/{session_id}")
    if part in (None, "part_3") or not Roadmap.query.filter_by(user_id=user_id).first():
        _refresh_roadmap(user_id)
    db.session.commit()
    return jsonify({"status": "success", "message": "Progress and Roadmap updated"}), 200


def _record_level_events(user_id, session_id):
    """After a completed assessment, logs what the level policy concluded and why (LevelEvent)."""
    if LevelEvent.query.filter_by(user_id=user_id, session_id=session_id).first():
        return  # already logged (a retried post)
    state = an.learner_state(wpl.general_records(Progress.query.filter_by(user_id=user_id).all()))
    if state["status"] != "active":
        return
    last = state["history"][-1]
    detail = {"score": last["score"], "level": last["level"], "trend": last["trend"], "change": last["change"],
              "decision": last["decision"], "working_level": state["working_level"],
              "declined": [d["name"] for d in state["comparison"]["declined"]],
              "improved": [d["name"] for d in state["comparison"]["improved"]],
              "next": state["next"], "policy_version": state["policy_version"]}
    events = [e for e in state["events"] if e["index"] == last["index"]] or [{"event": "no_change"}]
    for e in events:
        db.session.add(LevelEvent(user_id=user_id, session_id=session_id, event=e["event"],
                                  from_level=e.get("from") or last["working_level_before"],
                                  to_level=e.get("to") or state["working_level"], detail=detail))


def _refresh_roadmap(user_id):
    every = Progress.query.filter_by(user_id=user_id).all()
    records = wpl.general_records(every)  # the general level; workplace answers feed the weaknesses below
    sessions = an.sessions_of(records)
    raw, crit = an.recent_level(sessions)
    pathway = sessions[-1]["pathway"]
    recent = sorted(every, key=lambda r: r.timestamp, reverse=True)[:6]
    state = an.learner_state(records)
    goal = _identity_user(user_id)
    progress = wpl.goal_progress(goal, state, sessions, pathway)
    tasks = roadmap_svc.generate_weekly_plan(an.fmt(raw, pathway), pathway, recent[0].weakness, criteria=crit,
                                             recent_weaknesses=[r.weakness for r in recent],
                                             level=an.level_of(raw, pathway), state=state,
                                             goal_text=wpl.goal_context(goal, progress))
    existing_roadmap = Roadmap.query.filter_by(user_id=user_id).first()
    if existing_roadmap:
        existing_roadmap.tasks_json = tasks
    else:
        db.session.add(Roadmap(user_id=user_id, tasks_json=tasks))


# NEW: Required by Assessment Svc (5003) and Portal Svc (5005)
@learning_bp.route('/user-summary/<user_id>', methods=['GET'])
@internal_only  # Fix (D02)
def get_user_summary(user_id):
    """
    Aggregated performance summary for teachers, recruiters and the question generator.
    Fix (S5): the overall score is the learner's recent level (mean of the last three assessments, with teacher
    reviews applied), not the mean of every answer ever given, which hid improvement.
    """
    every = Progress.query.filter_by(user_id=user_id).all()
    # the general level only: workplace sessions are reported separately (workplace-profile)
    records, workplace_records = wpl.split(every)

    if not records:
        return jsonify({
            "user_id": user_id,
            "overall_score": 0,
            "pathway": "CEFR",
            "weakness": "No assessments completed yet",
            "total_sessions": 0,
            "workplace_sessions": len({r.session_id for r in workplace_records}),
        }), 200

    sessions = an.sessions_of(records)
    raw, crit = an.recent_level(sessions)
    latest = max(records, key=lambda r: r.timestamp)
    pathway = latest.pathway
    return jsonify({
        "user_id": user_id,
        "overall_score": an.fmt(raw, pathway),
        "latest_score": an.fmt(sessions[-1]["raw"], pathway),
        "level": an.level_of(raw, pathway),
        "criteria": crit,
        "weakest_criterion": an.weakest_criterion(crit),
        "improvement_index": an.improvement_index(sessions),
        "pathway": pathway,
        "weakness": latest.weakness,
        "total_sessions": len(sessions),
        "last_assessed": latest.timestamp.isoformat(),
        "pending_review": sum(1 for r in every if r.needs_review and r.reviewed_score is None),
        "workplace_sessions": len({r.session_id for r in workplace_records}),
    }), 200

# Required by Portal Svc (5005)
@learning_bp.route('/stats/global', methods=['GET'])
@internal_only  # Fix (D02)
def get_global_stats():
    avg_score = db.session.query(func.avg(Progress.score)).scalar() or 0
    total_users = db.session.query(Progress.user_id).distinct().count()
    return jsonify({
        "average_score": round(avg_score, 2),
        "total_active_students": total_users
    })


_part_view = reports.part_view  # the learner's full record of one answer


@learning_bp.route('/dashboard', methods=['GET'])
@validate_token
def get_user_dashboard():
    """The learner's dashboard. The top-level level fields are the general track's (a workplace session never
    moves the general level). "tracks" holds each track's level, criteria, improvement index and complete
    session history from the first session (scores only; GET /sessions/<id>/report has the answers), and
    "default_track" the one to show first."""
    user_id = request.user.get('user_id')
    every = Progress.query.filter_by(user_id=user_id).all()
    records, workplace_records = wpl.split(every)
    extra = _purpose_blocks(user_id, every, records, workplace_records)
    hist = reports.history(every, (extra.get("goal") or {}).get("focus"))
    level_sessions = an.sessions_of(records) or an.sessions_of(workplace_records)
    badges, best_streak = an.achievements(an.sessions_of(every), every, level_sessions=level_sessions)
    common = {"tracks": hist["tracks"], "default_track": hist["default_track"],
              "report_window_days": hist["report_window_days"], "pdf_max_sessions": hist["pdf_max_sessions"],
              "achievements": badges, "best_streak_days": best_streak, **extra}

    general = hist["tracks"].get("general")
    if not general:
        shown = hist["tracks"].get(hist["default_track"])
        return jsonify({"status": "success", "latest_overall_score": 0, "history": [],
                        "pathway": shown["pathway"] if shown else None, **common}), 200
    return jsonify({
        "status": "success",
        "pathway": general["pathway"],
        "latest_overall_score": general["latest_overall_score"],
        "current_level_score": general["current_level_score"],
        "current_level": general["current_level"],
        "criteria": general["criteria"],
        "weakest_criterion": general["weakest_criterion"],
        "improvement_index": general["improvement_index"],
        "history": general["history"],  # every general session, oldest to newest
        **common,
    }), 200


def _own_name(user_id):
    return _identity_user(user_id).get("full_name") or "Linguify learner"


def _pdf(content, filename):
    return Response(content, mimetype="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"})


def _pdf_module():
    try:
        from app.services import report_pdf
        return report_pdf
    except ImportError:  # reportlab not installed: everything else keeps working
        return None


def _pdf_unavailable():
    return jsonify({"error": "PDF reports are not available on this server (pip install reportlab)."}), 503


PUBLIC_WEB_URL = os.getenv("PUBLIC_WEB_URL", "http://127.0.0.1:8080").rstrip("/")


def _issue(user_id, kind, name, recipient, every, session=None):
    """Issues and stores a signed credential (a profile credential, or the one printed on a PDF report)."""
    from app.services import credentials as cr
    code = cr.new_code(lambda c: Credential.query.filter_by(code=c).first() is not None)
    payload = cr.build_payload(code, kind, name, recipient, every, session=session)
    text = cr.canonical(payload)
    cred = Credential(code=code, user_id=user_id, kind=kind, recipient=(recipient or None) and recipient[:160],
                      payload_json=text, signature=cr.sign(text), key_id=cr.key_id(),
                      expires_at=datetime.utcnow() + timedelta(days=cr.VALID_DAYS))
    db.session.add(cred)
    db.session.commit()
    return cred


def _verify_info(cred):
    return {"code": cred.code, "url": f"{PUBLIC_WEB_URL}/verify/{cred.code}", "recipient": cred.recipient}


def _session_report_response(user_id, session_id, fmt=None, name=None, recipient=None):
    every = Progress.query.filter_by(user_id=user_id).all()
    rep = reports.session_report(every, session_id)
    if not rep:
        return jsonify({"error": "Not found"}), 404
    if fmt != "pdf":
        return jsonify(rep), 200
    pdf = _pdf_module()
    if not pdf:
        return _pdf_unavailable()
    cred = _issue(user_id, "session_report", name, recipient, every, session=rep)
    return _pdf(pdf.session_pdf(rep, name or "Linguify learner", verify=_verify_info(cred)),
                f"linguify-session-{rep['date']}.pdf")


def _full_report_response(user_id, track, name, include_details=True, include_criteria=True, recipient=None):
    every = Progress.query.filter_by(user_id=user_id).all()
    hist = reports.history(every)
    block = hist["tracks"].get(track or hist["default_track"])  # a named track that does not exist: not found
    if not block:
        return jsonify({"error": "No assessments in this track yet"}), 404
    track = block["track"]
    if not include_criteria:  # the learner's profile link without the criteria
        block = {**block, "criteria": None, "weakest_criterion": None,
                 "history": [{**r, "criteria": {}} for r in block["history"]]}
    pdf = _pdf_module()
    if not pdf:
        return _pdf_unavailable()
    details = reports.reports_for_pdf(every, track, block) if include_details else []
    other = next((b for t, b in hist["tracks"].items() if t != track), None)
    cred = _issue(user_id, "progress_report", name, recipient, every)
    content = pdf.full_pdf(name or "Linguify learner", block, details, other=other, include_details=include_details,
                           verify=_verify_info(cred))
    return _pdf(content, f"linguify-progress-{track}-{block['last_date']}.pdf")


# --- verifiable credentials --------------------------------------------------------------------------------------

def _cred_view(cred):
    payload = json.loads(cred.payload_json)
    return {"code": cred.code, "kind": cred.kind, "recipient": cred.recipient, "status": cred.status,
            "issued_at": cred.issued_at.isoformat() if cred.issued_at else None,
            "expires_at": cred.expires_at.isoformat() if cred.expires_at else None,
            "verify_path": f"/verify/{cred.code}", "verify_url": f"{PUBLIC_WEB_URL}/verify/{cred.code}",
            "summary": {k: payload.get(k) for k in ("general", "workplace", "subject")}}


@learning_bp.route('/credentials', methods=['GET', 'POST'])
@validate_token
def my_credentials():
    """The learner's credentials (GET), or a new profile credential to add to a CV or LinkedIn (POST:
    name = full | initials, recipient optional)."""
    user_id = request.user.get('user_id')
    if request.method == 'POST':
        if request.user.get('role') == 'School Student':
            return jsonify({"error": "School student profiles cannot be shared."}), 403
        every = Progress.query.filter_by(user_id=user_id).all()
        if not every:
            return jsonify({"error": "Complete an assessment first."}), 400
        data = request.get_json() or {}
        full = _own_name(user_id)
        name = full if data.get('name') != 'initials' else \
            " ".join(p[0].upper() + "." for p in full.split() if p) or "Linguify learner"
        cred = _issue(user_id, "profile", name, (data.get('recipient') or '').strip()[:160] or None, every)
        return jsonify({"credential": _cred_view(cred)}), 201
    rows = Credential.query.filter_by(user_id=user_id).order_by(Credential.issued_at.desc()).limit(100).all()
    return jsonify({"credentials": [_cred_view(c) for c in rows]}), 200


@learning_bp.route('/credentials/<code>', methods=['DELETE'])
@validate_token
def revoke_credential(code):
    cred = Credential.query.filter_by(code=code.upper(), user_id=request.user.get('user_id')).first()
    if not cred:
        return jsonify({"error": "Not found"}), 404
    cred.revoked_at = cred.revoked_at or datetime.utcnow()
    db.session.commit()
    return jsonify({"credential": _cred_view(cred)}), 200


@learning_bp.route('/public/credential-key', methods=['GET'])
def credential_key():
    """The public key that checks every credential's signature (JWK, Ed25519)."""
    from app.services import credentials as cr
    return jsonify({"keys": [cr.public_jwk()], "issuer": cr.ISSUER}), 200


@learning_bp.route('/internal/credentials/<code>', methods=['GET'])
@internal_only
def internal_verify_credential(code):
    """Verification (portal's public /verify page): status, signature check and the signed content."""
    from app.services import credentials as cr
    cred = Credential.query.filter_by(code=(code or '').strip().upper()).first()
    if not cred:
        return jsonify({"status": "not_found"}), 404
    payload = json.loads(cred.payload_json)
    return jsonify({"status": cred.status, "signature_valid": cr.signature_valid(cred.payload_json, cred.signature,
                                                                                  cred.key_id),
                    "kind": cred.kind, "issued_at": cred.issued_at.isoformat() if cred.issued_at else None,
                    "expires_at": cred.expires_at.isoformat() if cred.expires_at else None,
                    "revoked_at": cred.revoked_at.isoformat() if cred.revoked_at else None,
                    "payload": payload, "credential": cr.as_vc(cred, payload), "public_key": cr.public_jwk()}), 200


# --- several learners in one call (portal: candidate pool, applicants, impact data) ---------------------------

def summary_of(every):
    """The general-level summary of user-summary, from records already loaded."""
    records, workplace_records = wpl.split(every)
    if not records:
        return {"overall_score": None, "total_sessions": 0,
                "workplace_sessions": len({r.session_id for r in workplace_records})}
    sessions = an.sessions_of(records)
    raw, crit = an.recent_level(sessions)
    pathway = sessions[-1]["pathway"]
    return {"overall_score": an.fmt(raw, pathway), "level": an.level_of(raw, pathway), "pathway": pathway,
            "criteria": crit, "weakest_criterion": an.weakest_criterion(crit),
            "improvement_index": an.improvement_index(sessions), "total_sessions": len(sessions),
            "last_assessed": sessions[-1]["date"].isoformat(),
            "workplace_sessions": len({r.session_id for r in workplace_records})}


def _measurement():
    from app.services import measurement
    return measurement.get(lambda: Progress.query.all())


@learning_bp.route('/internal/profiles', methods=['POST'])
@internal_only
def internal_profiles():
    """Workplace profiles and general summaries of up to 2,000 learners with one database query."""
    ids = [i for i in ((request.get_json() or {}).get('user_ids') or []) if isinstance(i, str)][:2000]
    by_user = {}
    if ids:
        for r in Progress.query.filter(Progress.user_id.in_(ids)).all():
            by_user.setdefault(r.user_id, []).append(r)
    return jsonify({"profiles": {uid: {**wpl.workplace_profile(rs), "summary": summary_of(rs)}
                                 for uid, rs in by_user.items()},
                    "measurement": _measurement()}), 200


@learning_bp.route('/sessions/<session_id>/report', methods=['GET'])
@validate_token
def my_session_report(session_id):
    """One of the learner's own sessions in full: every part with its question, answer, corrections and model
    answer (sessions of the report window; older ones keep their scores only)."""
    return _session_report_response(request.user.get('user_id'), session_id)


@learning_bp.route('/sessions/<session_id>/report.pdf', methods=['GET'])
@validate_token
def my_session_report_pdf(session_id):
    user_id = request.user.get('user_id')
    return _session_report_response(user_id, session_id, "pdf", _own_name(user_id))


@learning_bp.route('/report.pdf', methods=['GET'])
@validate_token
def my_full_report_pdf():
    """The learner's progress report: level, charts and every session's scores, with the answers of the most
    recent sessions of the report window (at most reports.PDF_MAX_SESSIONS)."""
    user_id = request.user.get('user_id')
    return _full_report_response(user_id, request.args.get('track'), _own_name(user_id))


# --- the same for the portal: recruiters (with the learner's consent) and the learner's profile link ---------

@learning_bp.route('/internal/history/<user_id>', methods=['GET'])
@internal_only
def internal_history(user_id):
    every = Progress.query.filter_by(user_id=user_id).all()
    return jsonify({"user_id": user_id, **reports.history(every, request.args.get('focus'))}), 200


@learning_bp.route('/internal/report/<user_id>/<session_id>', methods=['GET'])
@internal_only
def internal_session_report(user_id, session_id):
    return _session_report_response(user_id, session_id, request.args.get('format'), request.args.get('name'),
                                    request.args.get('recipient'))


@learning_bp.route('/internal/full-report/<user_id>', methods=['GET'])
@internal_only
def internal_full_report(user_id):
    return _full_report_response(user_id, request.args.get('track'), request.args.get('name'),
                                 include_details=request.args.get('details', '1') == '1',
                                 include_criteria=request.args.get('criteria', '1') == '1',
                                 recipient=request.args.get('recipient'))


def _purpose_blocks(user_id, every, records, workplace_records):
    """The learner's goal with its progress, and the workplace profile with its sessions (dashboard)."""
    goal = _identity_user(user_id)
    sessions = an.sessions_of(records)
    pathway = sessions[-1]["pathway"] if sessions else (goal.get("pathway") or "CEFR")
    state = an.learner_state(records) if records else None
    profile = wpl.workplace_profile(every)
    return {
        "goal": wpl.goal_progress(goal, state, sessions, pathway),
        "workplace": {**profile, "available": bool((goal.get("workplace_track") or {}).get("available")),
                      "suggested": bool((goal.get("workplace_track") or {}).get("suggested")),
                      "sessions": len({r.session_id for r in workplace_records})},
    }

@learning_bp.route('/learner-state/<user_id>', methods=['GET'])
@internal_only
def get_learner_state(user_id):
    """The level model and, with ?part=, the target level of that part of the session in progress
    (orchestrator). The session in progress is left out of the history and its answered parts adjust the
    target (placement Parts 2-3, and in-session adjustment)."""
    from app.services import level_policy
    session_id = request.args.get('session_id')
    part = request.args.get('part')
    track = request.args.get('track') or 'general'
    every = Progress.query.filter_by(user_id=user_id).all()
    general, workplace_records = wpl.split(every)
    records = general if track != "workplace" else workplace_records
    state = an.learner_state(general, exclude_session=session_id)
    out = {k: v for k, v in state.items() if k not in ("history",)}
    if part in ("part_1", "part_2", "part_3"):
        current = {p.part: p.effective_score for p in records if session_id and p.session_id == session_id and p.part}
        pathway = state["pathway"] if general else request.args.get('pathway')
        if track == "workplace":
            out["decision"] = _workplace_target(workplace_records, state, part, current, session_id,
                                                pathway or request.args.get('pathway'))
        else:
            out["decision"] = level_policy.target_for(state if state["status"] == "active" else None, part, current,
                                                      pathway)
        out["decision"]["policy_version"] = level_policy.POLICY_VERSION
        out["decision"]["track"] = track
    return jsonify(out), 200


def _workplace_target(workplace_records, general_state, part, current, session_id, pathway):
    """Target level of a workplace task: the workplace level model once there is a workplace session (the same
    policy: consolidate, stretch, recover, in-session adjustment); before that, the general working level, so a
    first workplace assessment is pitched where the learner already is (no new placement)."""
    from app.services import level_policy
    wstate = an.learner_state(workplace_records, exclude_session=session_id)
    if wstate["status"] == "active":
        decision = level_policy.target_for(wstate, part, current, pathway)
        decision["reason"] = "workplace track: " + decision.get("reason", "")
        return decision
    if general_state.get("status") == "active":
        base = general_state["working_level"]
        reason = f"first workplace assessment: aimed at the general working level {base}"
    else:
        base = "B1"
        reason = "first workplace assessment and no general assessment yet: the middle of the scale (B1)"
    target = base
    if current:
        shown = level_policy.level_of(sum(current.values()) / len(current), pathway)
        i, j = level_policy.LEVELS.index(base), level_policy.LEVELS.index(shown)
        target = level_policy.LEVELS[max(i - 1, min(i + 1, j))]
        if target != base:
            reason += f"; adjusted to {target} from the parts already answered"
    return {"target_level": target, "mode": "workplace_start", "reason": reason, "working_level": base}


@learning_bp.route('/level-path', methods=['GET'])
@validate_token
def get_level_path():
    """The learner's own level path: placement, current and working level, trend, what changed since earlier
    sessions, the next targets, and the logged decisions."""
    user_id = request.user.get('user_id')
    every = Progress.query.filter_by(user_id=user_id).all()
    general, workplace_records = wpl.split(every)
    if request.args.get('track') == 'workplace' and workplace_records:
        # the workplace track's own level model: the policy that aims its next tasks
        state = an.learner_state(workplace_records)
        return jsonify({**state, "track": "workplace", "history": state.get("history", [])[-12:],
                        "logged_events": []}), 200
    state = an.learner_state(general or every)
    logged = LevelEvent.query.filter_by(user_id=user_id).order_by(LevelEvent.created_at.desc()).limit(20).all()
    return jsonify({**state, "track": "general" if general else "workplace",
                    "history": state.get("history", [])[-12:],
                    "logged_events": [e.to_dict() for e in logged]}), 200


@learning_bp.route('/roadmap', methods=['GET'])
@validate_token
def get_user_roadmap():
    user_id = request.user.get('user_id')
    roadmap = Roadmap.query.filter_by(user_id=user_id).first()

    return jsonify({
        "status": "success",
        "tasks": roadmap.tasks_json if roadmap else []
    }), 200


# --- Human in the loop: teacher review of flagged answers (called by the portal for a teacher's own learners) ---

@learning_bp.route('/review-queue', methods=['POST'])
@internal_only
def review_queue():
    user_ids = (request.get_json() or {}).get('user_ids', [])
    if not user_ids:
        return jsonify({"items": []}), 200
    items = Progress.query.filter(Progress.user_id.in_(user_ids), Progress.needs_review.is_(True),
                                  Progress.reviewed_score.is_(None)).order_by(Progress.timestamp.desc()).limit(100).all()
    return jsonify({"items": [{**_part_view(p), "user_id": p.user_id, "pathway": p.pathway} for p in items]}), 200


@learning_bp.route('/record/<progress_id>', methods=['GET'])
@internal_only
def get_record(progress_id):
    p = Progress.query.get(progress_id)
    if not p:
        return jsonify({"error": "Not found"}), 404
    return jsonify({**_part_view(p), "user_id": p.user_id, "pathway": p.pathway}), 200


@learning_bp.route('/review/<progress_id>', methods=['POST'])
@internal_only
def submit_review(progress_id):
    """A teacher confirms or corrects a flagged AI score; the teacher's score is used from then on."""
    p = Progress.query.get(progress_id)
    if not p:
        return jsonify({"error": "Not found"}), 404
    data = request.get_json() or {}
    try:
        score = float(data.get('score', p.score))
    except (TypeError, ValueError):
        return jsonify({"error": "score must be a number"}), 400
    upper = 9.0 if str(p.pathway).upper() == 'IELTS' else 100.0
    if not 0 <= score <= upper:
        return jsonify({"error": f"score must be between 0 and {upper:g}"}), 400
    p.reviewed_score = an.round_half_band(score) if upper == 9.0 else round(score, 1)
    p.reviewed_by = data.get('reviewer_id')
    p.reviewed_at = datetime.utcnow()
    p.review_note = (data.get('note') or '')[:1000]
    detail = data.get('detail') if isinstance(data.get('detail'), dict) else {}
    p.review_detail = {k: str(v)[:120] for k, v in detail.items() if k in ("reviewer_name", "request_id", "class_code")}
    p.needs_review = False
    db.session.commit()
    if not detail.get("request_id"):  # a review request sends one notice for the whole assessment instead
        who = detail.get("reviewer_name") or "A teacher"
        _notice(p.user_id, "review", f"{who} checked one of your answers",
                (f"Note: {p.review_note[:120]}" if p.review_note else "Your teacher's score is now used for this answer."),
                f"/report/{p.session_id}" if p.session_id else "/dashboard")
    return jsonify({"status": "reviewed", "record": _part_view(p)}), 200


# --- Administration (called by the portal's admin console) ---

@learning_bp.route('/admin-stats', methods=['GET'])
@internal_only
def admin_stats():
    """Platform-wide assessment figures for the admin console."""
    from datetime import timedelta
    records = Progress.query.all()
    since = datetime.utcnow() - timedelta(days=30)
    per_day = {}
    for r in records:
        if r.timestamp and r.timestamp >= since:
            d = r.timestamp.strftime("%Y-%m-%d")
            per_day[d] = per_day.get(d, 0) + 1
    levels = {}
    for user_id in {r.user_id for r in records}:
        sessions = an.sessions_of(wpl.general_records([r for r in records if r.user_id == user_id]))
        raw, _ = an.recent_level(sessions)
        lvl = an.level_of(raw, sessions[-1]["pathway"])
        levels[lvl] = levels.get(lvl, 0) + 1
    spreads = [r.score_spread for r in records if r.score_spread is not None]
    flags = {}
    for r in records:
        for f in (r.flags or []):
            flags[f] = flags.get(f, 0) + 1
    return jsonify({
        "answers_scored": len(records),
        "assessments": len({r.session_id for r in records}),
        "learners_assessed": len({r.user_id for r in records}),
        "answers_30d": sum(per_day.values()),
        "per_day_30d": [{"date": d, "answers": n} for d, n in sorted(per_day.items())],
        "level_distribution": {l: levels.get(l, 0) for l in ("A1", "A2", "B1", "B2", "C1", "C2")},
        "pending_review": sum(1 for r in records if r.needs_review and r.reviewed_score is None),
        "teacher_reviewed": sum(1 for r in records if r.reviewed_score is not None),
        "mean_run_spread": round(sum(spreads) / len(spreads), 3) if spreads else None,
        "flags": flags,
        "workplace_assessments": len({r.session_id for r in records if wpl.track_of(r) == "workplace"}),
    }), 200


@learning_bp.route('/admin/user/<user_id>', methods=['GET'])
@internal_only
def admin_user_record(user_id):
    """One learner's complete score record for the admin console: level, criteria and every assessment."""
    records = Progress.query.filter_by(user_id=user_id).all()
    roadmap = Roadmap.query.filter_by(user_id=user_id).first()
    if not records:
        return jsonify({"user_id": user_id, "total_sessions": 0, "sessions": [],
                        "roadmap": roadmap.tasks_json if roadmap else []}), 200
    sessions = an.sessions_of(records)
    general_sessions = an.sessions_of(wpl.general_records(records))  # the level is the general track's
    pathway = general_sessions[-1]["pathway"]
    raw, crit = an.recent_level(general_sessions)
    return jsonify({
        "user_id": user_id,
        "pathway": pathway,
        "current_level_score": an.fmt(raw, pathway),
        "current_level": an.level_of(raw, pathway),
        "criteria": crit,
        "weakest_criterion": an.weakest_criterion(crit),
        "improvement_index": an.improvement_index(general_sessions),
        "total_sessions": len(sessions),
        "answers": len(records),
        "pending_review": sum(1 for r in records if r.needs_review and r.reviewed_score is None),
        "sessions": [{
            "session_id": s["session_id"],
            "date": s["date"].isoformat(),
            "score": an.fmt(s["raw"], s["pathway"]),
            "level": an.level_of(s["raw"], s["pathway"]),
            "pathway": s["pathway"],
            "criteria": s["criteria"],
            "track": wpl.track_of(s["parts"][0]),
            "parts": [_part_view(p) for p in s["parts"]],
        } for s in reversed(sessions[-50:])],  # newest first
        "roadmap": roadmap.tasks_json if roadmap else [],
        "level_state": {k: v for k, v in an.learner_state(wpl.general_records(records)).items() if k != "history"},
        "workplace_profile": wpl.workplace_profile(records),
    }), 200


@learning_bp.route('/workplace-profile/<user_id>', methods=['GET'])
@internal_only
def workplace_profile(user_id):
    """General level, workplace level, CEFR workplace competencies and delivery (portal: recruiters, the public
    profile link)."""
    return jsonify({"user_id": user_id, **wpl.workplace_profile(Progress.query.filter_by(user_id=user_id).all()),
                    "measurement": _measurement()}), 200


@learning_bp.route('/session-result/<session_id>', methods=['GET'])
@internal_only
def session_result(session_id):
    """One assessment's results (portal: a recruiter's screening task the learner completed). Only the parts of
    the given learner are returned."""
    user_id = request.args.get('user_id')
    parts = Progress.query.filter_by(session_id=session_id, user_id=user_id).order_by(Progress.timestamp).all() \
        if user_id else []
    if not parts:
        return jsonify({"session_id": session_id, "parts": [], "complete": False}), 200
    pathway = parts[-1].pathway
    raw = sum(p.effective_score for p in parts) / len(parts)
    by_comp = {}
    for p in parts:
        for c in wpl.competencies_of(p):
            by_comp.setdefault(c, []).append(p.effective_score)
    return jsonify({
        "session_id": session_id, "pathway": pathway, "complete": len({p.part for p in parts}) >= 3,
        "score": an.fmt(raw, pathway), "level": an.level_of(raw, pathway),
        "competencies": [{"key": c, "score": an.fmt(sum(v) / len(v), pathway),
                          "level": an.level_of(sum(v) / len(v), pathway)} for c, v in sorted(by_comp.items())],
        "delivery": wpl.delivery_summary(parts),
        "parts": [{"part": p.part, "score": an.fmt(p.effective_score, pathway),
                   "level": an.level_of(p.effective_score, pathway), "criteria": p.criteria,
                   "question": p.question, "transcript": p.transcript, "feedback": p.feedback,
                   "competencies": wpl.competencies_of(p), "reviewed": p.reviewed_score is not None,
                   "timestamp": p.timestamp.isoformat()} for p in parts],
    }), 200


@learning_bp.route('/admin/review-queue', methods=['GET'])
@internal_only
def admin_review_queue():
    """Answers across every class for the admin console.
    status=pending (flagged, waiting for a decision), reviewed (a teacher or admin decided) or flagged (any flag)."""
    status = request.args.get('status', 'pending')
    query = Progress.query
    if status == 'reviewed':
        query = query.filter(Progress.reviewed_score.isnot(None)).order_by(Progress.reviewed_at.desc())
    elif status == 'flagged':
        # JSON columns cannot be filtered portably, so flagged answers are picked after loading the newest ones
        query = query.order_by(Progress.timestamp.desc())
    else:
        query = query.filter(Progress.needs_review.is_(True), Progress.reviewed_score.is_(None)) \
            .order_by(Progress.timestamp.desc())
    rows = query.limit(1000 if status == 'flagged' else 200).all()
    if status == 'flagged':
        rows = [r for r in rows if r.flags][:200]
    return jsonify({"items": [{**_part_view(p), "user_id": p.user_id, "pathway": p.pathway,
                               "reviewed_by": p.reviewed_by,
                               "reviewed_at": p.reviewed_at.isoformat() if p.reviewed_at else None} for p in rows],
                    "pending_total": Progress.query.filter(Progress.needs_review.is_(True),
                                                           Progress.reviewed_score.is_(None)).count()}), 200


@learning_bp.route('/user/<user_id>', methods=['DELETE'])
@internal_only
def erase_user(user_id):
    """Right to erasure (PDPA): removes every score record and the roadmap of one user."""
    n = Progress.query.filter_by(user_id=user_id).delete()
    Roadmap.query.filter_by(user_id=user_id).delete()
    LevelEvent.query.filter_by(user_id=user_id).delete()
    Credential.query.filter_by(user_id=user_id).delete()  # their verification pages then say "not found"
    db.session.commit()
    return jsonify({"status": "deleted", "records": n}), 200


@learning_bp.route('/internal/export/<user_id>', methods=['GET'])
@internal_only
def export_user(user_id):
    """Everything the learning service holds about one learner (portal: "Download my data")."""
    records = Progress.query.filter_by(user_id=user_id).order_by(Progress.timestamp).all()
    roadmap = Roadmap.query.filter_by(user_id=user_id).first()
    return jsonify({
        "score_records": [{**_part_view(p), "session_id": p.session_id, "pathway": p.pathway} for p in records],
        "practice_plan": roadmap.tasks_json if roadmap else [],
        "level_decisions": [e.to_dict() for e in LevelEvent.query.filter_by(user_id=user_id).all()],
        "credentials": [{**_cred_view(c), "signed_content": json.loads(c.payload_json)}
                        for c in Credential.query.filter_by(user_id=user_id).all()],
    }), 200
