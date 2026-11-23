from flask import Blueprint, request, jsonify
from app.services.gemini_service import GeminiService
from app.services.session_service import (create_session, add_task, get_session, can_continue, mark_completed,
                                          latest_task, question_text)
import os
import requests
from app.utils.auth_check import validate_token, internal_headers, internal_only

PORTAL_SVC = os.getenv("PORTAL_SVC_URL", "http://127.0.0.1:5005")

session_bp = Blueprint('session', __name__)
internal_session_bp = Blueprint('internal_session', __name__, url_prefix='/internal/session')
gemini_svc = GeminiService()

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

    if existing_session_id:
        # Fix (S1): a session id from the browser is accepted only for the caller's own open, recent session,
        # so an invented id can no longer skip the plan allowance
        session = get_session(existing_session_id, user_id)
        if not can_continue(session):
            return jsonify({"error": "This assessment has ended. Please start a new one."}), 409
    elif part != 'part_1':
        return jsonify({"error": "An assessment starts with Part 1."}), 400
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
    task, gate_log, source = gemini_svc.generate_novel_task(part, pathway, user_id, previous_topic)

    if existing_session_id:
        session_id = existing_session_id
        add_task(session_id, user_id, part, task, gate_log, source)  # Fix (D08)
    else:
        session_id = create_session(user_id, pathway, task, part, gate_log, source)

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
                    "topic": item["task"].get("topic"),
                    "question": question_text(part, item["task"])}), 200


@internal_session_bp.route('/<session_id>/complete', methods=['POST'])
@internal_only
def complete_session(session_id):
    """Called when Part 3 has been scored; until then a failed part can be retried within the session."""
    mark_completed(session_id)
    return jsonify({"status": "completed"}), 200


GATES = ("safety", "level_declared", "format_fit", "clarity", "construct_fit", "duplicate_control")


@internal_session_bp.route('/stats', methods=['GET'])
@internal_only
def session_stats():
    """Question-generation quality for the admin console (same measures as tools/research/gate_report.py)."""
    from app.services.session_service import db as mongo
    total = mongo.sessions.count_documents({})
    completed = mongo.sessions.count_documents({"status": "COMPLETED"})
    tasks = [t for s in mongo.sessions.find({}, {"tasks": 1}) for t in s.get("tasks", [])
             if isinstance(t, dict) and "gates" in t]
    attempts = [a for t in tasks for a in t.get("gates", []) if isinstance(a, dict)]
    checked = [a for a in attempts if "error" not in a]
    fails = {g: sum(1 for a in checked if a.get(g) is False) for g in GATES}
    return jsonify({
        "sessions": total, "completed": completed,
        "tasks": len(tasks),
        "generated": sum(t.get("source") == "generated" for t in tasks),
        "bank_fallback": sum(t.get("source") == "bank_fallback" for t in tasks),
        "attempts": len(attempts), "unparseable": len(attempts) - len(checked),
        "gate_failures": fails,
    }), 200


@internal_session_bp.route('/user/<user_id>', methods=['DELETE'])
@internal_only
def erase_user_sessions(user_id):
    """Right to erasure (PDPA): removes the user's assessment sessions and generated tasks."""
    from app.services.session_service import db as mongo
    n = mongo.sessions.delete_many({"user_id": user_id}).deleted_count
    return jsonify({"status": "deleted", "sessions": n}), 200
