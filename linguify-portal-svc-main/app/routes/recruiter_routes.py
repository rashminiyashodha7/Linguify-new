from flask import Blueprint, request, jsonify
from app.models import db, JobRoleRequirement
from app.utils.auth_check import require_roles, internal_headers
import requests
from ..services.recommandation_service import predict_top_occupations, suitability, LEVELS
from app.billing.entitlements import consume
import os

recruiter_bp = Blueprint('recruiter', __name__, url_prefix='/api/portal/recruiter')

IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")  # IPv4 address avoids the 2 s delay (D03)
ASSESSMENT_SVC = os.getenv("ASSESSMENT_SVC_URL", "http://127.0.0.1:5003")

def normalize_score_to_percentage(score, pathway):
    """
    Converts both IELTS band scores (0-9) and CEFR scores (0-100)
    to a unified 0-100 percentage scale for fair recruiter evaluation.
    """
    try:
        score_val = float(score)
    except (ValueError, TypeError):
        return 0.0

    pathway_str = str(pathway or 'CEFR').upper()

    if 'IELTS' in pathway_str:
        # Scale 0-9 Band to 0-100 Percentage
        band = (score_val / 100.0) * 9.0 if score_val > 9.0 else score_val
        return round((band / 9.0) * 100.0, 2)

    return min(max(score_val, 0.0), 100.0)


def mask_email(email):
    """Recruiters see a masked address until the learner chooses to share contact details."""
    name, _, domain = str(email or "").partition("@")
    return f"{name[:2]}{'*' * max(1, len(name) - 2)}@{domain}" if domain else "Candidate"


def required_level_for(recruiter_id, role_title):
    req = JobRoleRequirement.query.filter_by(recruiter_id=recruiter_id, role_title=role_title) \
        .order_by(JobRoleRequirement.created_at.desc()).first()
    return (req.min_cefr if req and req.min_cefr in LEVELS else "B2"), bool(req)


def _summary(user_id):
    try:
        res = requests.get(f"{ASSESSMENT_SVC}/api/assessment/user/{user_id}/summary", timeout=10,
                           headers=internal_headers())
        return res.json() if res.status_code == 200 else {}
    except requests.RequestException as e:
        print(f"Error fetching summary for user {user_id}: {e}")
        return {}


@recruiter_bp.route('/candidates', methods=['GET'])
@require_roles('Recruiter')  # Fix (D01): recruiters only
def search_candidates():
    """
    Recruiter candidate discovery: only adult learners who opted in (S9), with masked e-mail addresses,
    their recent level and a transparent suitability score for the selected role.
    """
    role_title = request.args.get("role", "Product Manager")
    email_query = request.args.get("email", "").strip().lower()
    required_level, saved = required_level_for(request.user.get('user_id'), role_title)

    # Selected min score filter (0, 50, 70, 85)
    try:
        min_score_filter = float(request.args.get("min_score", 0))
    except ValueError:
        min_score_filter = 0.0

    try:
        # 1. Fetch the candidates who allow recruiters to see them, from Identity Svc
        res = requests.get(f"{IDENTITY_SVC}/api/auth/users/candidates", timeout=10, headers=internal_headers())
        candidates_raw = res.json().get("users", []) if res.status_code == 200 else []
    except Exception as e:
        print(f"Error fetching candidates from Identity Service: {e}")
        candidates_raw = []

    # 2. Filter candidates by email if an email query is provided
    if email_query:
        candidates_raw = [
            user for user in candidates_raw
            if email_query in str(user.get("email", "")).lower()
        ]

    candidate_profiles = []

    for user in candidates_raw:
        user_id = user.get("id")
        summary = _summary(user_id)
        raw_score = summary.get("overall_score")
        if raw_score is None:
            continue  # no assessment yet (or data unavailable): nothing to show rather than a guessed score
        pathway = summary.get("pathway") or user.get("pathway") or "CEFR"

        # Calculate unified score % for filtering & thresholding
        normalized_score = normalize_score_to_percentage(raw_score, pathway)

        # 4. Apply min score filter against unified percentage score
        if normalized_score >= min_score_filter:
            fit = suitability(pathway, raw_score, required_level, summary.get("criteria"))
            candidate_profiles.append({
                "user_id": user_id,
                "name": user.get("full_name") or "Candidate",
                "email": mask_email(user.get("email")),
                "role": user.get("role", "student"),
                "target_job_role": role_title,
                "pathway": pathway,
                "overall_score": raw_score,  # recent level, raw band/score for display
                "normalized_score": normalized_score,
                "grade_label": summary.get("grade_label"),
                "status_color": summary.get("status_color", "GREY"),
                "weakness": summary.get("weakness", "No critical weakness flagged."),
                "criteria": summary.get("criteria"),
                "total_sessions": summary.get("total_sessions"),
                "last_assessed": summary.get("last_assessed"),
                "suitability": fit,
                "is_match": bool(fit and fit["level_gap"] >= 0),
            })

    # Fix (D14): strongest candidates first, by suitability for the role and then by level
    candidate_profiles.sort(key=lambda c: (c["suitability"]["score"] if c["suitability"] else 0,
                                           c["normalized_score"]), reverse=True)

    return jsonify({
        "role_title": role_title,
        "required_level": required_level,
        "requirement_saved": saved,
        "total_candidates": len(candidate_profiles),
        "candidates": candidate_profiles,
        "notice": "Only learners who chose to be visible to recruiters are listed. Scores are practice estimates "
                  "from three criteria (pronunciation is not scored), not official test results."
    }), 200


@recruiter_bp.route('/candidate/<user_id>/recommendations', methods=['GET'])
@require_roles('Recruiter')  # Fix (D01): recruiters only
def get_candidate_recommendations(user_id):
    """Suitability for the recruiter's role and the exploratory job model's top-3 occupations."""
    # the candidate must have opted in to recruiter visibility (S9)
    try:
        res = requests.get(f"{IDENTITY_SVC}/api/auth/user/{user_id}", timeout=10, headers=internal_headers())
        visible = res.status_code == 200 and res.json().get("recruiter_visible") is True
    except requests.RequestException:
        visible = False
    if not visible:
        return jsonify({"error": "Candidate not found"}), 404

    # Opening a candidate uses one of the recruiter plan's monthly candidate views (re-opening is free)
    allowed, ent = consume(request.user.get('user_id'), request.user.get('role'), 'candidate_view', ref=user_id)
    if not allowed:
        return jsonify({"error": "You have used this month's candidate views. Upgrade to Recruiter Pro for more.",
                        "entitlement": ent}), 402

    summary = _summary(user_id)
    # Fix (S7): no invented default score; without data there is no recommendation
    pathway = summary.get("pathway")
    overall_score = summary.get("overall_score")
    grade_label = summary.get("grade_label")
    role_title = request.args.get("role", "")
    required_level, _ = required_level_for(request.user.get('user_id'), role_title)

    recommendations, note = predict_top_occupations(pathway, overall_score, grade_label)

    return jsonify({
        "user_id": user_id,
        "pathway": pathway,
        "overall_score": overall_score,
        "grade_label": grade_label,
        "criteria": summary.get("criteria"),
        "improvement_index": summary.get("improvement_index"),
        "suitability": suitability(pathway, overall_score, required_level, summary.get("criteria"))
        if overall_score is not None else None,
        "top_recommendations": recommendations,
        "model_note": note
    }), 200

@recruiter_bp.route('/job-requirements', methods=['GET', 'POST'])
@require_roles('Recruiter')  # Fix (D01): recruiters only
def manage_job_requirements():
    """
    Optional endpoint for recruiters to view and save job benchmarks.
    """
    # Fix (D14): the recruiter id comes from the verified token
    recruiter_id = request.user.get('user_id')

    if request.method == 'POST':
        data = request.get_json() or {}
        role_title = data.get('role_title')
        min_score = data.get('min_score', 70.0)
        min_cefr = data.get('min_cefr', 'B2')

        if not role_title:
            return jsonify({"error": "role_title is required"}), 400
        if min_cefr not in LEVELS:
            return jsonify({"error": "min_cefr must be one of " + ", ".join(LEVELS)}), 400

        requirement = JobRoleRequirement(
            recruiter_id=recruiter_id,
            role_title=role_title,
            min_score=min_score,
            min_cefr=min_cefr
        )
        db.session.add(requirement)
        db.session.commit()

        return jsonify({"message": "Job requirement saved", "requirement": requirement.to_dict()}), 201

    # GET method
    requirements = JobRoleRequirement.query.filter_by(recruiter_id=recruiter_id).all()
    return jsonify({"requirements": [r.to_dict() for r in requirements]}), 200
