"""Job suggestions for English-intensive professional roles in Sri Lanka (thesis FR13, Section 3.6.4.3).

GET /api/portal/jobs/fields                   job categories of the role catalogue (data/jobs), with role counts
GET /api/portal/jobs/catalogue                every role with its seniority tiers and the level each needs
GET /api/portal/jobs/search?q=nurse           O*NET job titles with their required CEFR level, band and OCDI
                                              (recruiters' requirement builder)
GET /api/portal/jobs/recommendations?field=&role=&tier=
                                              for the signed-in learner, from their CURRENT measured English:
                                              every role in the category with each tier's fit (trained model,
                                              app/services/job_fit.py), the best tier now and the next step, and,
                                              for the chosen target role, the gap per criterion and scale
"""
import os

import requests
from flask import Blueprint, jsonify, request

from app.services import job_fit, onet_service
from app.utils.auth_check import internal_headers, validate_token

jobs_bp = Blueprint('jobs', __name__, url_prefix='/api/portal/jobs')
LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")


@jobs_bp.route('/fields', methods=['GET'])
@validate_token
def fields():
    cat = job_fit.catalogue()
    if not cat["roles"]:
        return jsonify({"error": "The job catalogue is not available"}), 503
    counts = {}
    for r in cat["roles"]:
        counts[r["category"]] = counts.get(r["category"], 0) + 1
    return jsonify({"fields": [{"field": c["id"], "name": c["name"], "roles": counts.get(c["id"], 0)}
                               for c in cat["categories"]],
                    "attribution": onet_service.ATTRIBUTION}), 200


@jobs_bp.route('/catalogue', methods=['GET'])
@validate_token
def catalogue():
    cat = job_fit.catalogue()
    return jsonify({"version": cat.get("version"), "categories": cat.get("categories", []),
                    "roles": [{"id": r["id"], "title": r["title"], "category": r["category"],
                               "english_use": r["english_use"],
                               "tiers": [{"id": t["id"], "title": t["title"], "level": t["level"]} for t in r["tiers"]]}
                              for r in cat.get("roles", [])]}), 200


@jobs_bp.route('/search', methods=['GET'])
@validate_token
def search():
    try:
        limit = min(25, max(1, int(request.args.get("limit", 12))))
    except ValueError:
        limit = 12
    return jsonify({"results": onet_service.search_titles(request.args.get("q", ""), limit)}), 200


def _learner_evidence(user_id):
    """(workplace profile, summary) from the learning service; raises RequestException when it is down."""
    res = requests.get(f"{LEARNING_SVC}/api/learning/user-summary/{user_id}", timeout=10, headers=internal_headers())
    summary = res.json() if res.status_code == 200 else {}
    try:
        res = requests.get(f"{LEARNING_SVC}/api/learning/workplace-profile/{user_id}", timeout=10,
                           headers=internal_headers())
        workplace = res.json() if res.status_code == 200 else {}
    except (requests.RequestException, ValueError):
        workplace = {}
    return workplace, summary


@jobs_bp.route('/recommendations', methods=['GET'])
@validate_token
def recommendations():
    """Recomputed from the learner's current evidence on every request, so the suggestions move with the level."""
    user_id = request.user.get('user_id')
    cat = job_fit.catalogue()
    field = request.args.get("field") or None
    if field and field not in {c["id"] for c in cat["categories"]}:
        field = None  # an old O*NET field name saved before the catalogue: show every category
    try:
        workplace, summary = _learner_evidence(user_id)
    except requests.RequestException:
        return jsonify({"error": "Learning service unavailable"}), 503
    profile = job_fit.profile_from(workplace, summary)
    if not profile:
        return jsonify({"level": None, "field": field, "cards": [],
                        "message": "Complete an assessment to see the roles your spoken English fits."}), 200
    cards = job_fit.role_cards(profile, field)
    target = None
    role_id, tier_id = request.args.get("role"), request.args.get("tier")
    if role_id:
        role = next((r for r in cat["roles"] if r["id"] == role_id), None)
        if role:
            card = next((c for c in job_fit.role_cards(profile, role["category"]) if c["id"] == role_id), None)
            tier = next((t for t in card["tiers"] if t["tier"] == tier_id), None) if card else None
            target = {"role": card, "tier": tier or (card["tiers"][1] if card else None)}
    basis = "general" if (workplace.get("general") or {}).get("score") is not None or summary.get("total_sessions")         else "workplace"
    level = profile["level"]
    nxt = job_fit.LEVELS[job_fit.LEVELS.index(level) + 1] if level != "C2" else None
    return jsonify({"level": level, "score": profile["score"], "pathway": profile["pathway"], "basis": basis,
                    "field": field, "cards": cards, "target": target, "next_level": nxt,
                    "ready_total": sum(1 for c in cards if c["best"]), "field_total": len(cards),
                    "scales_measured": sorted(profile["scales"]), "note": job_fit.NOTE,
                    "model": job_fit.model_info(), "catalogue": cat.get("version")}), 200
