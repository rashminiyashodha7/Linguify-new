"""Role fit for English-intensive professional roles in Sri Lanka (replaces the level-only job model).

Catalogue: data/jobs/sl_professional_roles.json (56 roles, 13 categories, four seniority tiers each; built by
ml/job_matching/build_catalogue.py from O*NET 30.2 with documented Sri Lankan adjustments).

Model: app/ml_models/job_fit_model.joblib, trained by ml/job_matching/train.py. For one candidate and one role tier
it estimates the probability that the candidate's spoken English really fits the tier: at or above its level on
the overall score, fluency, vocabulary and the role's key workplace scales, and not two levels above it (a
better-matched, more senior tier exists). Inputs are the candidate's measured evidence (overall level, the three
criteria, the CEFR workplace scales, the number of sessions), so two candidates with the same CEFR level but
different strengths get different suggestions, and the estimate accounts for measurement error and missing
evidence. Model card, dataset and results: ml/job_matching/README.md.

Positions: a continuous CEFR scale, A1 = 1 ... C2 = 6 (B2 = 4.0 means "just B2"), from the score with the
thesis cut points (recommandation_service.candidate_level).
"""
import json
import os

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
CRITERIA = ("fluency_coherence", "lexical_resource", "grammar")
TIER_INDEX = {"trainee": 0, "associate": 1, "senior": 2, "lead": 3}
FEATURES = ["gap_overall", "gap_fluency", "gap_lexical", "gap_grammar", "scale_min_gap", "scale_mean_gap",
            "scale_missing_share", "sessions", "tier_index", "required", "is_lead"]
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
CATALOGUE_PATH = os.getenv("JOB_CATALOGUE", os.path.join(ROOT, "data", "jobs", "sl_professional_roles.json"))
MODEL_PATH = os.getenv("JOB_FIT_MODEL", os.path.join(os.path.dirname(__file__), "..", "ml_models",
                                                     "job_fit_model.joblib"))
NOTE = ("Suggested from your measured spoken English only (overall level, fluency, vocabulary, grammar and the "
        "workplace speaking scales), for English-intensive roles in Sri Lanka. Degrees, skills and experience "
        "also matter; levels per seniority come from O*NET 30.2 speaking demand with Sri Lankan adjustments.")

_catalogue, _model = None, None


def level_value(level):
    return float(LEVELS.index(level) + 1) if level in LEVELS else None


def catalogue():
    global _catalogue
    if _catalogue is None:
        try:
            with open(CATALOGUE_PATH, encoding="utf-8") as f:
                _catalogue = json.load(f)
        except (OSError, ValueError) as e:
            print(f"[job_fit] catalogue not available: {e}")
            _catalogue = {"roles": [], "categories": []}
    return _catalogue


def model():
    """{"model": estimator, "threshold": float, "features": [...], "version": ..., "metrics": {...}} or None."""
    global _model
    if _model is None:
        try:
            import joblib
            _model = joblib.load(MODEL_PATH)
        except Exception as e:  # noqa: BLE001 - a missing model falls back to the transparent rule
            print(f"[job_fit] model not available, using the rule: {e}")
            _model = False
    return _model or None


def features(profile, tier):
    """Feature vector for one candidate profile and one role tier (same function in training and serving).
    profile: {"overall": pos, "criteria": {crit: pos}, "scales": {scale: pos}, "sessions": n}"""
    r = level_value(tier["level"])
    overall = profile["overall"]
    crit = profile.get("criteria") or {}
    scales = profile.get("scales") or {}
    needed = tier.get("scales") or []
    have = [scales[k] - r for k in needed if scales.get(k) is not None]
    return [
        overall - r,
        crit.get("fluency_coherence", overall) - r,
        crit.get("lexical_resource", overall) - r,
        crit.get("grammar", overall) - r,
        min(have) if have else 0.0,
        sum(have) / len(have) if have else 0.0,
        1 - len(have) / len(needed) if needed else 1.0,
        float(min(8, profile.get("sessions") or 1)),
        float(TIER_INDEX.get(tier["id"], 1)),
        r,
        1.0 if tier["id"] == "lead" else 0.0,
    ]


def rule_fit(profile, tier):
    """Transparent fallback (and the baseline in the evaluation): the measured overall level meets the tier and is
    less than two levels above it."""
    gap = profile["overall"] - level_value(tier["level"])
    return 1.0 if 0 <= gap < 1.5 else 0.0


def probabilities(profile, pairs):
    """pairs: [(role, tier)] -> list of fit probabilities."""
    m = model()
    if not pairs:
        return []
    if not m:
        return [rule_fit(profile, t) for _, t in pairs]
    X = [features(profile, t) for _, t in pairs]
    return [float(p) for p in m["model"].predict_proba(X)[:, 1]]


def threshold():
    m = model()
    return float(m["threshold"]) if m else 0.5


def _position(pathway, score):
    from app.services.recommandation_service import candidate_level
    return candidate_level(pathway, score)[1] if score is not None else None


def profile_from(workplace, summary=None):
    """Build the model's profile from the learning service's workplace profile (general level, criteria and the
    workplace scales) or, without it, the user summary. None when the learner has no assessment yet."""
    workplace = workplace or {}
    g = workplace.get("general") or {}
    if g.get("score") is not None:
        pathway, score, crit, sessions = g.get("pathway"), g.get("score"), g.get("criteria") or {}, g.get("sessions")
    elif summary and summary.get("total_sessions"):
        pathway, score, crit, sessions = (summary.get("pathway"), summary.get("overall_score"),
                                          summary.get("criteria") or {}, summary.get("total_sessions"))
    elif (workplace.get("workplace") or {}).get("score") is not None:
        w = workplace["workplace"]
        pathway, score, crit, sessions = w.get("pathway"), w.get("score"), {}, w.get("sessions")
    else:
        return None
    overall = _position(pathway, score)
    out = {"overall": overall, "pathway": pathway, "score": score, "sessions": sessions or 1,
           "level": LEVELS[min(5, int(overall) - 1)],
           "criteria": {k: _position(pathway, v) for k, v in crit.items() if k in CRITERIA and v is not None},
           "scales": {}}
    for c in workplace.get("competencies") or []:
        if c.get("score") is not None:
            out["scales"][c["key"]] = _position(c.get("pathway") or pathway, c["score"])
    return out


def _tier_view(role, tier, p, thr, profile):
    r = level_value(tier["level"])
    scales = profile.get("scales") or {}
    gaps = []
    for k in tier["scales"]:
        v = scales.get(k)
        gaps.append({"scale": k, "required": tier["level"],
                     "status": "not_assessed" if v is None else "met" if v >= r else "below"})
    crit = profile.get("criteria") or {}
    crit_gaps = [{"criterion": k, "status": "met" if crit.get(k, profile["overall"]) >= r else "below"}
                 for k in ("fluency_coherence", "lexical_resource", "grammar")]
    status = ("ready" if p >= thr else "close" if p >= 0.2 or (profile["overall"] >= r - 0.6) else "goal")
    if profile["overall"] - r >= 1.5:
        status = "above"
    return {"role": role["id"], "tier": tier["id"], "title": tier["title"], "tier_name": tier["name"],
            "level": tier["level"], "fit": round(p, 3), "status": status, "scales": gaps, "criteria": crit_gaps}


def role_cards(profile, category=None):
    """Every role in the category with each tier's fit for this candidate; the tier that fits best is marked."""
    cat = catalogue()
    roles = [r for r in cat["roles"] if not category or r["category"] == category]
    pairs = [(r, t) for r in roles for t in r["tiers"]]
    probs = probabilities(profile, pairs)
    thr = threshold()
    out, i = [], 0
    for r in roles:
        tiers = []
        for t in r["tiers"]:
            tiers.append(_tier_view(r, t, probs[i], thr, profile))
            i += 1
        ready = [x for x in tiers if x["status"] == "ready"]
        best = max(ready, key=lambda x: (TIER_INDEX[x["tier"]], x["fit"])) if ready else None
        nxt = next((x for x in tiers if x["status"] in ("close", "goal")
                    and (not best or TIER_INDEX[x["tier"]] > TIER_INDEX[best["tier"]])), None)
        out.append({"id": r["id"], "title": r["title"], "category": r["category"], "category_name": r["category_name"],
                    "english_use": r["english_use"], "onet_code": r["onet_code"], "ocdi": r["ocdi"],
                    "basis": r["basis"], "tiers": tiers, "best": best["tier"] if best else None,
                    "next": nxt["tier"] if nxt else None,
                    "best_fit": best["fit"] if best else max(x["fit"] for x in tiers)})
    out.sort(key=lambda c: (c["best"] is None, -(TIER_INDEX.get(c["best"], -1)), -c["best_fit"]))
    return out


def top_roles(profile, category=None, n=3):
    """Recruiter view: the n roles this candidate's English fits best, each at the highest tier that fits now.
    The same order and the same tier as the learner's own list (role_cards), so both sides see the same roles."""
    out = []
    for c in role_cards(profile, category)[:n]:
        pick = next((t for t in c["tiers"] if t["tier"] == c["best"]), None) or max(c["tiers"], key=lambda t: t["fit"])
        out.append({**pick, "role_id": c["id"], "role_title": c["title"], "category": c["category"],
                    "category_name": c["category_name"]})
    return out


def category_name(category_id):
    return next((c["name"] for c in catalogue()["categories"] if c["id"] == category_id), None)


def goal_of(profile, user):
    """The learner's own goal role and tier (Settings / dashboard), with how their English fits it now."""
    role_id, tier_id = (user or {}).get("career_role"), (user or {}).get("career_tier")
    role = next((r for r in catalogue()["roles"] if r["id"] == role_id), None) if role_id else None
    if not role:
        return None
    tier = next((t for t in role["tiers"] if t["id"] == tier_id), None) or role["tiers"][1]
    view = None
    if profile:
        card = next((c for c in role_cards(profile, role["category"]) if c["id"] == role["id"]), None)
        view = next((t for t in (card or {}).get("tiers", []) if t["tier"] == tier["id"]), None)
    return {"role_id": role["id"], "role_title": role["title"], "tier": tier["id"], "title": tier["title"],
            "level": tier["level"], "category": role["category"], "category_name": role["category_name"],
            "status": (view or {}).get("status"), "fit": (view or {}).get("fit")}


def candidate_roles(profile, user, category=None, n=3):
    """What a recruiter sees about a candidate's job fit, in step with the learner's dashboard: the category is
    the one asked for, else the category the learner chose to follow (job_field), else every category."""
    known = {c["id"] for c in catalogue()["categories"]}
    own = (user or {}).get("job_field")
    own = own if own in known else None
    use = category if category in known else own
    return {"category": use, "category_name": category_name(use) if use else None,
            "own_category": own, "own_category_name": category_name(own) if own else None,
            "roles": top_roles(profile, use, n) if profile else [], "goal": goal_of(profile, user)}


def find_role(text):
    """A catalogue role whose title or tier title matches the recruiter's role text (for the category)."""
    q = (text or "").strip().lower()
    if not q:
        return None
    for r in catalogue()["roles"]:
        names = [r["title"].lower()] + [t["title"].lower() for t in r["tiers"]]
        if q in names or any(n in q or q in n for n in names if len(n) > 4 and len(q) > 4):
            return r
    return None


def model_info():
    m = model()
    if not m:
        return {"kind": "rule", "note": "Model file not found: the transparent level rule is used."}
    return {"kind": "model", "version": m.get("version"), "algorithm": m.get("algorithm"),
            "trained_at": m.get("trained_at"), "metrics": m.get("metrics"), "threshold": m.get("threshold")}
