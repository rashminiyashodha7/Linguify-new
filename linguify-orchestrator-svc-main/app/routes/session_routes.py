from flask import Blueprint, request, jsonify
from app.services.gemini_service import GeminiService
from app.services import audience as aud
from app.services.session_service import (create_session, add_task, get_session, can_continue, mark_completed,
                                          latest_task, question_text)
import os
import requests
from app.utils.auth_check import validate_token, internal_headers, internal_only

PORTAL_SVC = os.getenv("PORTAL_SVC_URL", "http://127.0.0.1:5005")

session_bp = Blueprint('session', __name__)
internal_session_bp = Blueprint('internal_session', __name__, url_prefix='/internal/session')
gemini_svc = GeminiService()


def _screening_invite(screening_id, user_id):
    """The recruiter's screening invitation for this learner (portal service), or None."""
    try:
        res = requests.get(f"{PORTAL_SVC}/internal/screening/{screening_id}", timeout=10,
                           headers=internal_headers(), params={"user_id": user_id})
        return res.json() if res.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None

@session_bp.route('/start', methods=['POST'])
@validate_token
def start_session():
    # Receive the part from the frontend (e.g., "part_1")
    data = request.get_json() or {}
    part = data.get('part', 'part_1')
    if part not in ('part_1', 'part_2', 'part_3'):
        return jsonify({"error": "Unknown part"}), 400

    existing_session_id = data.get('session_id')

    user_id = request.user.get('user_id')
    pathway = request.user.get('pathway')
    role = request.user.get('role')
    audience = aud.audience_of(role)
    track = data.get('track') or 'general'
    screening_id = data.get('screening_id')
    invite = None
    if track not in aud.TRACKS:
        return jsonify({"error": "Unknown assessment track"}), 400

    if existing_session_id:
        # Fix (S1): a session id from the browser is accepted only for the caller's own open, recent session,
        # so an invented id can no longer skip the plan allowance
        session = get_session(existing_session_id, user_id)
        if not can_continue(session):
            return jsonify({"error": "This assessment has ended. Please start a new one."}), 409
        # the track and the screening invitation are fixed when the session starts
        track = session.get("track", "general")
        screening_id = session.get("screening_id")
        invite = _screening_invite(screening_id, user_id) if screening_id else None
    elif part != 'part_1':
        return jsonify({"error": "An assessment starts with Part 1."}), 400
    elif screening_id:
        # A recruiter's screening task: a workplace assessment for one job, paid for by the recruiter, so the
        # learner's own monthly allowance is not used. Only the invited learner can start it, once.
        invite = _screening_invite(screening_id, user_id)
        if not invite:
            return jsonify({"error": "This screening invitation is not available."}), 404
        if invite.get("status") not in ("invited",):
            return jsonify({"error": "This screening task has already been started or closed."}), 409
        track = "workplace"
    elif track == "workplace" and not aud.workplace_allowed(role):
        return jsonify({"error": "The workplace and interview track is for university students and working "
                                 "professionals."}), 403
    else:
        # A new assessment uses one of the plan's monthly assessments (thesis Section 4.10.4)
        try:
            res = requests.post(f"{PORTAL_SVC}/internal/billing/consume", timeout=10, headers=internal_headers(),
                                json={"user_id": user_id, "role": request.user.get('role'), "kind": "assessment"})
        except requests.RequestException:
            return jsonify({"error": "Plan service unavailable, please try again shortly"}), 503
        if res.status_code == 402:
            return jsonify({"error": "You have used this month's assessments on your plan.",
                            "upgrade": True, "entitlement": res.json()}), 402
        if res.status_code != 200:
            return jsonify({"error": "Plan service unavailable, please try again shortly"}), 503

    # gated generation; Part 3 is linked to the Part 2 topic (D08)
    previous_topic = data.get('previous_topic')
    if part == 'part_3' and existing_session_id:
        p2 = latest_task(session, 'part_2')
        if p2:  # the server's own Part 2 topic, not the browser's copy
            previous_topic = p2["task"].get("topic") or p2["task"].get("cue_card") or previous_topic
    role_context = None
    if invite:
        role_context = (str(invite.get("role_title") or "")[:100] + ". " +
                        str(invite.get("job_description") or "")[:600]).strip(". ")
    task, gate_log, source = gemini_svc.generate_novel_task(part, pathway, user_id, previous_topic,
                                                            session_id=existing_session_id, audience=audience,
                                                            track=track, role_context=role_context)

    if existing_session_id:
        session_id = existing_session_id
        add_task(session_id, user_id, part, task, gate_log, source)  # Fix (D08)
    else:
        session_id = create_session(user_id, pathway, task, part, gate_log, source, track=track,
                                    audience=audience, screening_id=screening_id if invite else None)
        if invite:
            try:  # links the session to the invitation, which marks it as started
                requests.post(f"{PORTAL_SVC}/internal/screening/{screening_id}/session", timeout=10,
                              headers=internal_headers(), json={"user_id": user_id, "session_id": session_id})
            except requests.RequestException as e:
                print(f"[screening] could not link session {session_id}: {e}")

    return jsonify({
        "status": "success",
        "session_id": session_id,
        "task": task
    }), 201


@internal_session_bp.route('/<session_id>/task', methods=['GET'])
@internal_only
def task_for_scoring(session_id):
    """Fix (S2): the assessment service reads the question from here instead of trusting the browser."""
    part = request.args.get('part', '')
    session = get_session(session_id, request.args.get('user_id'))
    item = latest_task(session, part) if session else None
    if not item:
        return jsonify({"error": "No such task in this session"}), 404
    return jsonify({"session_id": session_id, "part": part, "status": session.get("status"),
                    "pathway": session.get("pathway"), "source": item.get("source"),
                    "target_level": item["task"].get("target_level"),
                    "level_policy": item["task"].get("level_policy"),
                    "question_levels": item["task"].get("question_levels"),
                    "track": session.get("track", "general"), "audience": session.get("audience"),
                    "competencies": item["task"].get("competencies"),
                    "screening_id": session.get("screening_id"),
                    "topic": item["task"].get("topic"),
                    "question": question_text(part, item["task"])}), 200


@internal_session_bp.route('/<session_id>/complete', methods=['POST'])
@internal_only
def complete_session(session_id):
    """Called when Part 3 has been scored; until then a failed part can be retried within the session."""
    mark_completed(session_id)
    return jsonify({"status": "completed"}), 200


from app.services.question_gates import GATE_NAMES as GATES  # seven Stage A gates (Table 11)


@internal_session_bp.route('/stats', methods=['GET'])
@internal_only
def session_stats():
    """Question-generation quality for the admin console (same measures as tools/research/gate_report.py)."""
    from app.services.session_service import db as mongo
    total = mongo.sessions.count_documents({})
    completed = mongo.sessions.count_documents({"status": "COMPLETED"})
    tasks = [t for s in mongo.sessions.find({}, {"tasks": 1}) for t in s.get("tasks", [])
             if isinstance(t, dict) and "gates" in t]
    # generation attempts only; the "bank" entry records the gates and score of a fallback item
    attempts = [a for t in tasks for a in t.get("gates", []) if isinstance(a, dict) and a.get("attempt") not in ("bank", "placement")]
    checked = [a for a in attempts if "error" not in a]
    unparseable = len(attempts) - len(checked)  # failed replies are only in the session logs
    # question_items is the complete audit record (every generation attempt, including research batches), so
    # gate and Stage B figures come from it once it exists; older sessions only have their gate logs
    items = list(mongo.question_items.find({"source": "generated"}, {"gates": 1, "stage_b": 1}))
    if items:
        checked = [{**i["gates"], "stage_b": i.get("stage_b")} for i in items]
    fails = {g: sum(1 for a in checked if a.get(g) is False) for g in GATES}
    scored = [a["stage_b"] for a in checked if isinstance(a.get("stage_b"), dict)]
    decisions = {d: sum(1 for b in scored if b.get("decision") == d) for d in ("promote", "revise", "reject")}
    critical = {}
    for b in scored:
        for c in b.get("critical", []):
            critical[c] = critical.get(c, 0) + 1
    backends = {}
    for a in checked:
        if a.get("similarity_backend"):
            backends[a["similarity_backend"]] = backends.get(a["similarity_backend"], 0) + 1
    return jsonify({
        "sessions": total, "completed": completed,
        "tasks": len(tasks),
        "generated": sum(t.get("source") == "generated" for t in tasks),
        "bank_fallback": sum(t.get("source") == "bank_fallback" for t in tasks),
        "placement": sum(t.get("source") == "placement_bank" for t in tasks),
        "workplace_sessions": mongo.sessions.count_documents({"track": "workplace"}),
        "screening_sessions": mongo.sessions.count_documents({"screening_id": {"$ne": None, "$exists": True}}),
        "audience_fit_failures": mongo.question_items.count_documents({"gates.audience_fit": False}),
        "attempts": (len(items) + unparseable) if items else len(attempts),
        "unparseable": unparseable,
        "gate_failures": fails,
        "stage_b": {"scored": len(scored), "decisions": decisions, "critical": critical,
                    "mean_score": round(sum(b["final_score"] for b in scored) / len(scored), 1) if scored else None},
        "similarity_backends": backends,
        "question_items": mongo.question_items.count_documents({}),
    }), 200


def _task_view(t):
    """One question task for the admin console: the wording, where it came from and how its gates went."""
    task = t.get("task") or {}
    attempts = [a for a in t.get("gates", []) if isinstance(a, dict) and a.get("attempt") not in ("bank", "placement")]
    failed = sorted({g for a in attempts for g in GATES if a.get(g) is False})
    used = next((a for a in t.get("gates", []) if isinstance(a, dict) and a.get("accepted")), {})
    stage_b = used.get("stage_b") or {}
    rejected = [a["stage_b"]["decision"] for a in attempts if isinstance(a.get("stage_b"), dict) and not a.get("accepted")]
    return {"part": t.get("part"), "source": t.get("source"), "topic": task.get("topic"),
            "target_level": task.get("target_level"), "question": question_text(t.get("part"), task),
            "track": task.get("track", "general"), "audience": task.get("audience"),
            "audience_fit": used.get("audience_fit"),
            "attempts": len(attempts), "failed_gates": failed,
            "quality_score": stage_b.get("final_score"), "quality_decision": stage_b.get("decision"),
            "quality_criteria": stage_b.get("criteria"), "stage_b_not_promoted": rejected,
            "similarity": used.get("max_bank_similarity"), "similarity_backend": used.get("similarity_backend")}


def _iso(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


@internal_session_bp.route('/user/<user_id>', methods=['GET'])
@internal_only
def user_sessions(user_id):
    """A user's assessment sessions (newest first) for the admin console's user page."""
    from app.services.session_service import db as mongo
    rows = mongo.sessions.find({"user_id": user_id}, {"_id": 0}).sort("created_at", -1).limit(50)
    return jsonify({"sessions": [{
        "session_id": s.get("session_id"), "status": s.get("status"), "pathway": s.get("pathway"),
        "created_at": _iso(s.get("created_at")), "completed_at": _iso(s.get("completed_at")),
        "tasks": [_task_view(t) for t in s.get("tasks", []) if isinstance(t, dict)],
    } for s in rows]}), 200


@internal_session_bp.route('/recent-tasks', methods=['GET'])
@internal_only
def recent_tasks():
    """The newest question tasks across all sessions (generated by Gemini or taken from the banks)."""
    from app.services.session_service import db as mongo
    try:
        limit = min(200, max(1, int(request.args.get("limit", 60))))
    except ValueError:
        limit = 60
    source = request.args.get("source")
    out = []
    for s in mongo.sessions.find({}, {"_id": 0, "tasks": 1, "created_at": 1, "session_id": 1, "pathway": 1}) \
            .sort("created_at", -1).limit(limit * 2):
        for t in reversed([t for t in s.get("tasks", []) if isinstance(t, dict)]):
            if source and t.get("source") != source:
                continue
            out.append({**_task_view(t), "session_id": s.get("session_id"), "pathway": s.get("pathway"),
                        "created_at": _iso(s.get("created_at"))})
        if len(out) >= limit:
            break
    return jsonify({"tasks": out[:limit]}), 200


@internal_session_bp.route('/banks', methods=['GET'])
@internal_only
def question_banks():
    """The three question banks (data/banks.json) used for exemplars, gates and fallback questions."""
    from app.services.question_gates import BANKS
    return jsonify(BANKS), 200


@internal_session_bp.route('/user/<user_id>', methods=['DELETE'])
@internal_only
def erase_user_sessions(user_id):
    """Right to erasure (PDPA): removes the user's assessment sessions and generated tasks."""
    from app.services.session_service import db as mongo
    n = mongo.sessions.delete_many({"user_id": user_id}).deleted_count
    return jsonify({"status": "deleted", "sessions": n}), 200
