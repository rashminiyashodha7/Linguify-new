from datetime import datetime
from flask import Blueprint, request, jsonify
from app.models import db, Progress, Roadmap
from app.services.roadmap_service import RoadmapService
from app.services import analytics_service as an
from sqlalchemy import func
from app.utils.auth_check import validate_token, internal_only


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
        needs_review=bool(data.get('needs_review'))))
    db.session.flush()

    # 2. Update the roadmap from the recent record, not from this one answer
    _refresh_roadmap(user_id)
    db.session.commit()
    return jsonify({"status": "success", "message": "Progress and Roadmap updated"}), 200


def _refresh_roadmap(user_id):
    records = Progress.query.filter_by(user_id=user_id).all()
    sessions = an.sessions_of(records)
    raw, crit = an.recent_level(sessions)
    pathway = sessions[-1]["pathway"]
    recent = sorted(records, key=lambda r: r.timestamp, reverse=True)[:6]
    tasks = roadmap_svc.generate_weekly_plan(an.fmt(raw, pathway), pathway, recent[0].weakness, criteria=crit,
                                             recent_weaknesses=[r.weakness for r in recent],
                                             level=an.level_of(raw, pathway))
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
    records = Progress.query.filter_by(user_id=user_id).all()

    if not records:
        return jsonify({
            "user_id": user_id,
            "overall_score": 0,
            "pathway": "CEFR",
            "weakness": "No assessments completed yet",
            "total_sessions": 0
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
        "pending_review": sum(1 for r in records if r.needs_review and r.reviewed_score is None),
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


def _part_view(p):
    return {"id": p.id, "part": p.part, "score": p.effective_score, "ai_score": p.score,
            "reviewed": p.reviewed_score is not None, "review_note": p.review_note,
            "needs_review": bool(p.needs_review) and p.reviewed_score is None,
            "weakness": p.weakness, "criteria": p.criteria, "metrics": p.metrics, "question": p.question,
            "transcript": p.transcript, "feedback": p.feedback, "next_step": p.next_step, "flags": p.flags or [],
            "score_spread": p.score_spread, "audit": p.audit,
            "timestamp": p.timestamp.isoformat()}


@learning_bp.route('/dashboard', methods=['GET'])
@validate_token
def get_user_dashboard():
    user_id = request.user.get('user_id')
    records = Progress.query.filter_by(user_id=user_id).all()

    if not records:
        return jsonify({
            "status": "success",
            "latest_overall_score": 0,
            "history": [],
            "achievements": an.achievements([], [])[0],
        }), 200

    sessions = an.sessions_of(records)
    pathway = sessions[-1]["pathway"]
    raw, crit = an.recent_level(sessions)
    badges, best_streak = an.achievements(sessions, records)

    grouped_history = [{
        "session_id": s["session_id"],
        "date": s["date"].strftime("%Y-%m-%d"),
        "score": an.fmt(s["raw"], pathway),
        "parts_completed": len(s["parts"]),
        "criteria": s["criteria"],
        # the learner's own full score record: question, transcript, criteria, metrics and feedback (audit trail)
        "breakdown": [_part_view(p) for p in s["parts"]],
        "weaknesses": [p.weakness for p in s["parts"] if p.weakness],
    } for s in sessions]

    return jsonify({
        "status": "success",
        "pathway": pathway,
        "latest_overall_score": grouped_history[-1]["score"],
        "current_level_score": an.fmt(raw, pathway),
        "current_level": an.level_of(raw, pathway),
        "criteria": crit,
        "weakest_criterion": an.weakest_criterion(crit),
        "improvement_index": an.improvement_index(sessions),
        "achievements": badges,
        "best_streak_days": best_streak,
        "history": grouped_history[-10:],  # oldest to newest, for the chart
    }), 200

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
    p.needs_review = False
    db.session.commit()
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
        sessions = an.sessions_of([r for r in records if r.user_id == user_id])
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
    }), 200


@learning_bp.route('/user/<user_id>', methods=['DELETE'])
@internal_only
def erase_user(user_id):
    """Right to erasure (PDPA): removes every score record and the roadmap of one user."""
    n = Progress.query.filter_by(user_id=user_id).delete()
    Roadmap.query.filter_by(user_id=user_id).delete()
    db.session.commit()
    return jsonify({"status": "deleted", "records": n}), 200
