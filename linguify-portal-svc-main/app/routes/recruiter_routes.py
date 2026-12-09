from flask import Blueprint, request, jsonify
from app.models import db, JobRoleRequirement, Invitation
from ..services import access, people
from ..services import decision as dc
from app.utils.auth_check import require_roles, internal_headers
import requests
from ..services.recommandation_service import suitability, LEVELS
from ..services import job_fit
from ..services import onet_service
from ..services import workplace_match as wm
from app.billing.entitlements import consume
from app.routes.cv_routes import cv_info
import os

recruiter_bp = Blueprint('recruiter', __name__, url_prefix='/api/portal/recruiter')

IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")  # IPv4 address avoids the 2 s delay (D03)
ASSESSMENT_SVC = os.getenv("ASSESSMENT_SVC_URL", "http://127.0.0.1:5003")
LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")


def _workplace_profile(user_id):
    """General level, workplace level and CEFR workplace competencies (learning service), or None."""
    try:
        res = requests.get(f"{LEARNING_SVC}/api/learning/workplace-profile/{user_id}", timeout=10,
                           headers=internal_headers())
        return res.json() if res.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


def wm_labels():
    return {k: v.get("label", k) for k, v in wm.COMPETENCIES.items()}


def role_competencies(recruiter_id, role_title):
    """The workplace scales the recruiter's saved requirement for this role names (may be empty)."""
    req = JobRoleRequirement.query.filter_by(recruiter_id=recruiter_id, role_title=role_title) \
        .order_by(JobRoleRequirement.created_at.desc()).first()
    return wm.valid(req.competencies) if req else []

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
    """The role's required speaking level: the recruiter's saved requirement first, then the O*NET requirement
    of the job title (thesis 3.6.4.1), else B2. Returns (level, saved, required_band, source)."""
    req = JobRoleRequirement.query.filter_by(recruiter_id=recruiter_id, role_title=role_title) \
        .order_by(JobRoleRequirement.created_at.desc()).first()
    if req and req.min_cefr in LEVELS:
        return req.min_cefr, True, None, "recruiter"
    onet = onet_service.requirement_for(role_title)
    if onet:
        return onet["required_level"], False, onet["min_band"], "onet"
    return "B2", False, None, "default"


def _summary(user_id):
    try:
        res = requests.get(f"{ASSESSMENT_SVC}/api/assessment/user/{user_id}/summary", timeout=10,
                           headers=internal_headers())
        return res.json() if res.status_code == 200 else {}
    except requests.RequestException as e:
        print(f"Error fetching summary for user {user_id}: {e}")
        return {}


def _grade(score, pathway):
    level = dc.level_of(float(score), pathway)
    label = f"Band {float(score):.1f} ({level})" if dc.scale_of(pathway) == "IELTS" else f"{score} ({level})"
    colour = "GREEN" if LEVELS.index(level) >= 3 else "YELLOW" if level == "B1" else "RED"
    return label, colour


@recruiter_bp.route('/candidates', methods=['GET'])
@require_roles('Recruiter')  # Fix (D01): recruiters only
def search_candidates():
    """
    The opted-in pool (adult learners who chose to be visible, S9) against a role, for a recruiter whose
    organisation is verified. Masked e-mail addresses; there is no e-mail search, so a recruiter cannot test
    whether a given person uses Linguify. Each candidate has an uncertainty-aware decision (meets / borderline /
    below) and the order is by decision and evidence, never by English score (services/decision.py). The
    profiles of all candidates come in one call per service.
    """
    me = request.user.get('user_id')
    state = people.recruiter_state(me)
    if not state["verified"]:
        return jsonify({"error": people.BLOCK_MESSAGES["unverified"], "code": "unverified"}), 403
    role_title = request.args.get("role", "Product Manager")
    required_level, saved, required_band, source = required_level_for(me, role_title)
    competencies = wm.valid(request.args.get("competencies", "").split(",")) or role_competencies(me, role_title)
    levels = {c: required_level for c in competencies}
    try:
        min_score_filter = float(request.args.get("min_score", 0))
    except ValueError:
        min_score_filter = 0.0

    users = [u for u in people.visible_candidates() if u.get("role") in people.ADULT_LEARNERS]
    profiles, measurement = people.profiles([u["id"] for u in users])
    candidate_profiles = []
    for user in users:
        profile = profiles.get(user["id"]) or {}
        summary = profile.get("summary") or {}
        raw_score = summary.get("overall_score")
        if raw_score is None:
            continue  # no general assessment yet: nothing to show rather than a guessed score
        pathway = summary.get("pathway") or user.get("pathway") or "CEFR"
        normalized_score = normalize_score_to_percentage(raw_score, pathway)
        if normalized_score < min_score_filter:
            continue
        fit = suitability(pathway, raw_score, required_level, summary.get("criteria"), required_band)
        grade_label, colour = _grade(raw_score, pathway)
        decision = dc.decide(profile, levels, None if levels else required_level, measurement, wm_labels())
        candidate_profiles.append({
            "user_id": user["id"],
            "name": user.get("full_name") or "Candidate",
            "email": mask_email(user.get("email")),
            "role": user.get("role", "student"),
            "target_job_role": role_title,
            "pathway": pathway,
            "overall_score": raw_score,  # recent level, raw band/score for display
            "normalized_score": normalized_score,
            "grade_label": grade_label,
            "status_color": colour,
            "criteria": summary.get("criteria"),
            "total_sessions": summary.get("total_sessions"),
            "last_assessed": summary.get("last_assessed"),
            "suitability": fit,  # thesis Eq. 3.8, kept for reference; the decision below is what the view leads with
            "decision": decision,
            "is_match": decision["overall"] == "meets",
            "workplace": profile.get("workplace"),
            "competencies": profile.get("competencies", []),
            "competency_match": wm.competency_match(profile, required_level, competencies),
        })

    # grouped by decision, then evidence strength and recency, with a daily seeded tie-break (no score ranking)
    candidate_profiles = dc.fair_order(candidate_profiles, f"{me}:{role_title}", id_of=lambda c: c["user_id"])

    return jsonify({
        "role_title": role_title,
        "required_level": required_level,
        "requirement_saved": saved,
        "requirement_source": source,
        "required_band": required_band,
        "onet_attribution": onet_service.ATTRIBUTION if source == "onet" else None,
        "total_candidates": len(candidate_profiles),
        "candidates": candidate_profiles,
        "competencies": competencies,
        "competency_catalogue": wm.COMPETENCIES,
        "counts": dc.counts([c["decision"] for c in candidate_profiles]),
        "measurement": measurement,
        "method": dc.METHOD,
        "notice": "Only learners who chose to be visible to recruiters are listed, grouped by the English requirement "
                  "and not ranked by score. Levels are assessed against the published CEFR and IELTS Speaking "
                  "descriptors on three criteria (pronunciation is estimated separately), and a teacher can review any "
                  "result."
    }), 200


@recruiter_bp.route('/candidate/<user_id>/recommendations', methods=['GET'])
@require_roles('Recruiter')  # Fix (D01): recruiters only
def get_candidate_recommendations(user_id):
    """The English decision for the recruiter's role, suitability (thesis Eq. 3.8) and the exploratory job model.
    The candidate must be reachable: in the opted-in pool (verified organisations) or an applicant (S9)."""
    me = request.user.get('user_id')
    state = people.recruiter_state(me)
    candidate = access.can_reach(me, user_id, pool=state["verified"])
    if not candidate:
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
    required_level, _, required_band, source = required_level_for(request.user.get('user_id'), role_title)

    profile = _workplace_profile(user_id)
    competencies = wm.valid(request.args.get("competencies", "").split(",")) or         role_competencies(request.user.get('user_id'), role_title)
    # role fit (job_fit: catalogue of English-intensive Sri Lankan roles + the trained model; ml/job_matching):
    # the three roles and seniority tiers this candidate's measured English fits best, within the category of the
    # recruiter's role when the catalogue knows it. Replaces the level-only model that gave everyone at a level
    # the same three IT jobs.
    fit_profile = job_fit.profile_from(profile, summary)
    catalogue_role = job_fit.find_role(role_title)
    # the category: the recruiter's role when the catalogue knows it, or the one asked for, else the category the
    # learner follows on their own dashboard, so both sides see the same suggested roles
    category = request.args.get("category") or (catalogue_role["category"] if catalogue_role else None)
    fit = job_fit.candidate_roles(fit_profile, candidate if isinstance(candidate, dict) else {}, category, 3)
    recommendations = fit["roles"]
    note = job_fit.NOTE if fit_profile else "No suggestion: the candidate has no assessment yet."

    return jsonify({
        "user_id": user_id,
        "pathway": pathway,
        "overall_score": overall_score,
        "grade_label": grade_label,
        "criteria": summary.get("criteria"),
        "improvement_index": summary.get("improvement_index"),
        "suitability": suitability(pathway, overall_score, required_level, summary.get("criteria"), required_band)
        if overall_score is not None else None,
        "requirement_source": source,
        "top_recommendations": recommendations,
        "role_category": fit["category_name"],
        "role_category_id": fit["category"],
        "candidate_category": fit["own_category_name"],
        "candidate_goal": fit["goal"],
        "categories": [{"id": c["id"], "name": c["name"]} for c in job_fit.catalogue()["categories"]],
        "model_note": note,
        "job_model": job_fit.model_info(),
        "workplace_profile": wm.summary(profile),
        "competency_match": wm.competency_match(profile, required_level, competencies),
        "decision": dc.decide(profile, {c: required_level for c in competencies},
                              None if competencies else required_level, (profile or {}).get("measurement"),
                              wm_labels()),
        "evidence": (profile or {}).get("evidence"),
        "contact": access.contact_of(me, candidate),
        # the candidate's own profile links, always the latest they saved (Settings > Profile)
        "name": candidate.get("full_name") if isinstance(candidate, dict) else None,
        "username": candidate.get("username") if isinstance(candidate, dict) else None,
        "linkedin_url": candidate.get("linkedin_url") if isinstance(candidate, dict) else None,
        "cv": cv_info(user_id),
        "invitations": {i.kind: i.status for i in Invitation.query.filter_by(recruiter_id=me, candidate_id=user_id)
                        .order_by(Invitation.created_at).all()},
        "reports_allowed": access.reports_allowed(me, candidate),
        "recruiter": {"verified": state["verified"], "can_contact": state["can_contact"],
                      "blocked_reason": state["blocked_reason"]},
        "competency_catalogue": wm.COMPETENCIES,
        "required_level": required_level,
        "role_title": role_title,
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

        # one requirement per role title: saving again updates it (the requirement builder keeps its statements)
        requirement = JobRoleRequirement.query.filter_by(recruiter_id=recruiter_id, role_title=role_title) \
            .order_by(JobRoleRequirement.created_at.desc()).first()
        if not requirement:
            requirement = JobRoleRequirement(recruiter_id=recruiter_id, role_title=role_title)
            db.session.add(requirement)
        requirement.min_score, requirement.min_cefr = min_score, min_cefr
        requirement.competencies = wm.valid(data.get('competencies'))
        requirement.scale_levels = {c: min_cefr for c in requirement.competencies} or None
        requirement.descriptors = None
        db.session.commit()

        return jsonify({"message": "Job requirement saved", "requirement": requirement.to_dict()}), 201

    # GET method
    requirements = JobRoleRequirement.query.filter_by(recruiter_id=recruiter_id).all()
    return jsonify({"requirements": [r.to_dict() for r in requirements],
                    "competency_catalogue": wm.COMPETENCIES}), 200
