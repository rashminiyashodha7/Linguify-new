"""Recruiter hub and the learner's side of it: Linguify as a consent-first spoken-English evidence layer that
fits into hiring done elsewhere (CVs, LinkedIn, applicant tracking), not a job board.

Recruiter
  GET    /api/portal/recruiter/status                        organisation verification, contact limits
  GET    /api/portal/recruiter/descriptors?role=             can-do statements and the O*NET reference level
  GET    /api/portal/recruiter/requirements                  the recruiter's role requirements
  POST   /api/portal/recruiter/requirements                  create / update (standard setting; justification)
  DELETE /api/portal/recruiter/requirements/<id>
  POST   /api/portal/recruiter/requirements/impact           impact data before saving (applicants, opted-in pool)
  POST   /api/portal/recruiter/requirements/<id>/applicants  verify applicants from their share links (batch)
  GET    /api/portal/recruiter/requirements/<id>/applicants  decisions (meets / borderline / below), fair order
  PATCH  /api/portal/recruiter/applications/<id>             status and note
  POST   /api/portal/recruiter/requirements/<id>/screen      screening tasks to several candidates
  GET    /api/portal/recruiter/pool?requirement_id=          the opted-in pool against a requirement (verified only)
  POST   /api/portal/recruiter/invitations                   request reports or contact details (verified only)
  GET    /api/portal/recruiter/invitations
  DELETE /api/portal/recruiter/invitations/<id>
Learner
  GET    /api/portal/student/invitations                     requests from recruiters, with their verification
  POST   /api/portal/student/invitations/<id>/respond        accept / decline
  POST   /api/portal/student/report-recruiter                report a recruiter
  GET    /api/portal/student/opportunities                   published requirement cards the learner can answer
  POST   /api/portal/student/opportunities/<id>/interest     signal interest (a few per month)
  DELETE /api/portal/student/opportunities/<id>/interest     withdraw
Public
  GET    /api/portal/public/verify/<code>                    check a credential or a PDF's code
  GET    /api/portal/public/verify-key                       the public key (JWK)
"""
import json
import os
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request

from app.models import (Application, Invitation, InterestSignal, JobRoleRequirement, RecruiterReport,
                        ScreeningInvite, db)
from app.services import access, onet_service, people
from app.services import decision as dc
from app.services import workplace_match as wm
from app.utils.auth_check import require_roles

hub_bp = Blueprint('hub', __name__, url_prefix='/api/portal')
LEARNERS = ('School Student', 'University Student', 'Working Professional')
LEVELS = dc.LEVELS
SIGNALS_PER_MONTH = int(os.getenv("INTEREST_SIGNALS_PER_MONTH", "5"))
INVITATION_DAYS = 14
CARD_DAYS = (7, 90, 30)
MAX_BATCH = 200
MAX_APPLICANTS = 500
POOL_PAGE = 24
REPORT_REASONS = ("scam", "harassment", "misleading", "other")
DESCRIPTORS_PATH = os.getenv("ROLE_DESCRIPTORS_JSON", os.path.join(os.path.dirname(__file__), "..", "..", "..", "data",
                                                                   "role_descriptors.json"))
try:
    _CATALOGUE = json.load(open(DESCRIPTORS_PATH, encoding="utf-8"))
except (OSError, ValueError):
    _CATALOGUE = {"descriptors": [], "version": None}
DESCRIPTORS = {d["id"]: d for d in _CATALOGUE.get("descriptors", [])}
LABELS = {k: v.get("label", k) for k, v in wm.COMPETENCIES.items()}


def _me():
    return request.user.get('user_id')


def _err(msg, status, **extra):
    return jsonify({"error": msg, **extra}), status


# --- requirement builder (descriptor-based standard setting) -----------------------------------------------------

def catalogue_pick(role_id, tier_id):
    """(role, tier) from Linguify's job catalogue (data/jobs), the same roles learners see, or (None, None)."""
    from app.services import job_fit
    role = next((r for r in job_fit.catalogue()["roles"] if r["id"] == role_id), None) if role_id else None
    tier = next((t for t in role["tiers"] if t["id"] == tier_id), None) if role else None
    return role, tier


def recommendation(role_title, role_id=None, tier_id=None):
    """The reference level of a role: the level of the chosen catalogue role and seniority tier; else its O*NET
    requirement; else B2 (labelled as a default)."""
    role, tier = catalogue_pick(role_id, tier_id)
    if role and tier:
        scales = list(dict.fromkeys(["interview", "information_exchange"] + list(tier.get("scales") or [])))
        return {"level": tier["level"], "source": "catalogue", "occupation": f"{role['title']} · {tier['title']}",
                "field": role["category_name"], "category": role["category"], "ocdi": role.get("ocdi"),
                "english_use": role.get("english_use"),
                "suggested_scales": {s: tier["level"] for s in scales if s in wm.COMPETENCIES}, "attribution": None}
    onet = onet_service.requirement_for(role_title) if role_title else None
    if onet:
        level, source = onet["required_level"], "onet"
    else:
        level, source = "B2", "default"
    # a starting point only: every role has an interview and exchanges information; roles with a high oral
    # communication demand also need meetings and putting a case
    scales = ["interview", "information_exchange"]
    if onet and onet.get("ocdi", 0) >= 70:
        scales += ["meetings", "putting_a_case"]
    return {"level": level, "source": source, "occupation": (onet or {}).get("occupation"),
            "field": (onet or {}).get("field"), "ocdi": (onet or {}).get("ocdi"),
            "suggested_scales": {s: level for s in scales if s in wm.COMPETENCIES},
            "attribution": onet_service.ATTRIBUTION if onet else None}


def levels_from(descriptor_ids, overrides=None):
    """Each scale needs the highest level among its chosen statements; then the recruiter's own levels."""
    levels = {}
    for d in (DESCRIPTORS[i] for i in descriptor_ids or [] if i in DESCRIPTORS):
        if d["scale"] not in levels or LEVELS.index(d["level"]) > LEVELS.index(levels[d["scale"]]):
            levels[d["scale"]] = d["level"]
    for scale, level in (overrides or {}).items():
        if scale in wm.COMPETENCIES:
            if level in LEVELS:
                levels[scale] = level
            elif level in (None, "", "none"):
                levels.pop(scale, None)
    return levels


def above_reference(levels, reference):
    """The scales set more than one level above the reference level (they need a job-relatedness note)."""
    ref = LEVELS.index(reference) if reference in LEVELS else LEVELS.index("B2")
    return [s for s, l in levels.items() if LEVELS.index(l) > ref + 1]


@hub_bp.route('/recruiter/status', methods=['GET'])
@require_roles('Recruiter')
def recruiter_status():
    return jsonify({**people.recruiter_state(_me()), "limits": {
        "invites_per_day": people.INVITES_PER_DAY, "learner_invites_per_week": people.INCOMING_PER_WEEK,
        "reports_pause": people.OPEN_REPORTS_BLOCK}}), 200


@hub_bp.route('/recruiter/descriptors', methods=['GET'])
@require_roles('Recruiter')
def descriptors():
    return jsonify({"version": _CATALOGUE.get("version"), "about": _CATALOGUE.get("about"),
                    "scales": {k: {"label": v.get("label"), "cefr_scale": v.get("cefr_scale")}
                               for k, v in wm.COMPETENCIES.items()},
                    "descriptors": list(DESCRIPTORS.values()),
                    "recommendation": recommendation((request.args.get('role') or '').strip(),
                                                     request.args.get('role_id'), request.args.get('tier'))}), 200


def _general_level(req_levels, req):
    return None if req_levels else (req.min_cefr if req and req.min_cefr in LEVELS else "B2")


def _requirement_view(req, counts=None):
    return {**req.to_dict(), "counts": counts}


@hub_bp.route('/recruiter/requirements', methods=['GET', 'POST'])
@require_roles('Recruiter')
def requirements():
    me = _me()
    if request.method == 'GET':
        rows = JobRoleRequirement.query.filter_by(recruiter_id=me).order_by(JobRoleRequirement.created_at.desc()).all()
        out = []
        for r in rows:
            apps = Application.query.filter_by(requirement_id=r.id).all()
            out.append(_requirement_view(r, {"applicants": sum(a.source == 'link' for a in apps),
                                             "interested": sum(a.source == 'interest' for a in apps)}))
        return jsonify({"requirements": out}), 200
    data = request.get_json() or {}
    cat_role, cat_tier = catalogue_pick(data.get('catalogue_role'), data.get('catalogue_tier'))
    if data.get('catalogue_role') and not (cat_role and cat_tier):
        return _err("Choose a role and seniority from the list.", 400)
    role_title = (data.get('role_title') or (cat_tier or {}).get('title') or '').strip()[:100]
    if not role_title:
        return _err("Choose the role.", 400)
    req = None
    if data.get('id'):
        req = JobRoleRequirement.query.filter_by(id=data['id'], recruiter_id=me).first()
        if not req:
            return _err("Not found", 404)
    chosen = [i for i in dict.fromkeys(data.get('descriptors') or []) if i in DESCRIPTORS]
    levels = levels_from(chosen, data.get('scale_levels'))
    rec = recommendation(role_title, cat_role and cat_role["id"], cat_tier and cat_tier["id"])
    if not levels and (data.get('general_level') or '') not in LEVELS:
        return _err("Choose at least one can-do statement or a level for a scale.", 400)
    high = above_reference(levels, rec["level"])
    justification = (data.get('justification') or '').strip()[:1000]
    if high and len(justification) < 15:
        return _err(f"{', '.join(LABELS.get(s, s) for s in high)} is set more than one level above the reference "
                    f"level for this role (CEFR {rec['level']}). Explain briefly why the job needs it.", 400,
                    code="justification_required", scales=high, reference=rec)
    publish = bool(data.get('publish'))
    state = people.recruiter_state(me) if publish else None
    if publish and not state["verified"]:
        return _err(people.BLOCK_MESSAGES["unverified"], 403, code="unverified")
    if not req:
        req = JobRoleRequirement(recruiter_id=me, role_title=role_title)
        db.session.add(req)
    req.role_title = role_title
    req.catalogue_role, req.catalogue_tier = (cat_role or {}).get("id"), (cat_tier or {}).get("id")
    req.descriptors, req.scale_levels = chosen, levels
    req.competencies = list(levels)
    req.min_cefr = max(levels.values(), key=LEVELS.index) if levels else data['general_level']
    req.recommended_level, req.onet_occupation = rec["level"], rec["occupation"]
    req.justification = justification or None
    req.updated_at = datetime.utcnow()
    if publish:
        lo, hi, default = CARD_DAYS
        try:
            days = min(hi, max(lo, int(data.get('days') or default)))
        except (TypeError, ValueError):
            days = default
        req.published, req.org_name = True, (state["organisation"] or {}).get("name")
        req.job_url = (data.get('job_url') or '').strip()[:300] or None
        req.location = (data.get('location') or '').strip()[:120] or None
        if not req.closes_at or data.get('days'):
            req.closes_at = datetime.utcnow() + timedelta(days=days)
    elif 'publish' in data:
        req.published = False
    db.session.commit()
    return jsonify({"requirement": req.to_dict(), "reference": rec}), 201


@hub_bp.route('/recruiter/requirements/<req_id>', methods=['DELETE'])
@require_roles('Recruiter')
def delete_requirement(req_id):
    req = JobRoleRequirement.query.filter_by(id=req_id, recruiter_id=_me()).first()
    if not req:
        return _err("Not found", 404)
    Application.query.filter_by(requirement_id=req.id).delete()
    InterestSignal.query.filter_by(requirement_id=req.id).delete()
    db.session.delete(req)
    db.session.commit()
    return jsonify({"status": "deleted"}), 200


def _decisions(ids, levels, general_level):
    profiles, measurement = people.profiles(ids)
    return {uid: dc.decide(profiles.get(uid), levels, general_level, measurement, LABELS) for uid in ids}, measurement


def _per_scale(decisions, levels):
    out = {}
    for scale in levels:
        rows = [r for d in decisions for r in d["rows"] if r["key"] == scale]
        out[scale] = {s: sum(r["status"] == s for r in rows) for s in ("meets", "borderline", "below", "not_assessed")}
    return out


@hub_bp.route('/recruiter/requirements/impact', methods=['POST'])
@require_roles('Recruiter')
def impact():
    """Impact data for a requirement before it is saved: how many of the recruiter's applicants, and of the
    opted-in pool, would meet it, be borderline or fall below (standard setting with consequences data)."""
    me = _me()
    data = request.get_json() or {}
    levels = levels_from(data.get('descriptors'), data.get('scale_levels'))
    general = None if levels else (data.get('general_level') if data.get('general_level') in LEVELS else "B2")
    out = {"scale_levels": levels, "general_level": general, "applicants": None, "pool": None,
           "reference": recommendation((data.get('role_title') or '').strip(), data.get('catalogue_role'),
                                       data.get('catalogue_tier'))}
    if data.get('requirement_id'):
        apps = Application.query.filter_by(requirement_id=data['requirement_id'], recruiter_id=me).all()
        ids = [a.candidate_id for a in apps if access.application_active(a)[0]]
        decisions, _ = _decisions(ids, levels, general)
        out["applicants"] = {**dc.counts(list(decisions.values())), "per_scale": _per_scale(decisions.values(), levels)}
    if people.recruiter_state(me)["verified"]:
        ids = [u["id"] for u in people.visible_candidates()]
        decisions, measurement = _decisions(ids, levels, general)
        out["pool"] = {**dc.counts(list(decisions.values())), "per_scale": _per_scale(decisions.values(), levels)}
        out["measurement"] = measurement
    return jsonify(out), 200


# --- applicants: verify the candidates the recruiter already has -------------------------------------------------

def _own_requirement(req_id):
    return JobRoleRequirement.query.filter_by(id=req_id, recruiter_id=_me()).first()


@hub_bp.route('/recruiter/requirements/<req_id>/applicants', methods=['GET', 'POST'])
@require_roles('Recruiter')
def applicants(req_id):
    req = _own_requirement(req_id)
    if not req:
        return _err("Not found", 404)
    me = _me()
    if request.method == 'POST':
        raw = (request.get_json() or {}).get('links')
        items = raw if isinstance(raw, list) else str(raw or '').replace(',', '\n').split()
        items = [str(x).strip() for x in items if str(x).strip()][:MAX_BATCH]
        if not items:
            return _err("Paste one or more share links.", 400)
        if Application.query.filter_by(requirement_id=req.id).count() + len(items) > MAX_APPLICANTS:
            return _err(f"A requirement can hold at most {MAX_APPLICANTS} applicants.", 400)
        results = []
        for text in items:
            token = people.token_from(text)
            share = people.by_share(token, what='verify', viewer=me) if token else None
            if not share:
                results.append({"input": text[:120], "ok": False,
                                "error": "Not an active Linguify share link (it may have been revoked or expired)."})
                continue
            app = Application.query.filter_by(requirement_id=req.id, candidate_id=share["id"]).first()
            if not app:
                app = Application(recruiter_id=me, requirement_id=req.id, candidate_id=share["id"], source='link')
                db.session.add(app)
            app.source, app.grant_token, app.updated_at = 'link', token, datetime.utcnow()
            results.append({"input": text[:120], "ok": True, "candidate_id": share["id"]})
        db.session.commit()
        return jsonify({"results": results, "added": sum(r["ok"] for r in results)}), 201
    return jsonify(_applicant_list(req, request.args.get('source'))), 200


def _applicant_list(req, source=None):
    me = req.recruiter_id
    apps = Application.query.filter_by(requirement_id=req.id).all()
    if source in ('link', 'interest'):
        apps = [a for a in apps if a.source == source]
    shares, active_ids = {}, []
    for a in apps:
        ok, share = access.application_active(a)
        if ok:
            active_ids.append(a.candidate_id)
            if share:
                shares[a.id] = share
    levels = req.levels
    general = _general_level(levels, req)
    decisions, measurement = _decisions(active_ids, levels, general)
    candidates = people.users([a.candidate_id for a in apps])
    invites = {}
    for inv in Invitation.query.filter(Invitation.recruiter_id == me,
                                       Invitation.candidate_id.in_([a.candidate_id for a in apps] or [''])).all():
        invites.setdefault(inv.candidate_id, {})[inv.kind] = inv.status
    screens = {s.candidate_id: s.status for s in ScreeningInvite.query.filter(
        ScreeningInvite.recruiter_id == me, ScreeningInvite.role_title == req.role_title,
        ScreeningInvite.candidate_id.in_([a.candidate_id for a in apps] or [''])).all()}
    items = []
    for a in apps:
        cand = candidates.get(a.candidate_id) or {}
        share = shares.get(a.id)
        active = a.candidate_id in active_ids
        settings = (share or {}).get("share_settings") or {}
        if a.source == 'link':
            name = cand.get("full_name") if settings.get("show_name") else \
                " ".join(p[0].upper() + "." for p in str(cand.get("full_name") or "").split() if p) or "Candidate"
        else:
            name = cand.get("full_name") or "Candidate"
        items.append({"application_id": a.id, "candidate_id": a.candidate_id, "name": name if active else "Share ended",
                      "source": a.source, "active": active, "status": a.status, "note": a.note,
                      "share": ({"path": f"/p/{a.grant_token}", **((share or {}).get("grant") or {})}
                                if a.source == 'link' and active else None),
                      "decision": decisions.get(a.candidate_id) if active else None,
                      "contact": access.contact_of(me, cand) if active else None,
                      "invitations": invites.get(a.candidate_id, {}), "screening": screens.get(a.candidate_id),
                      "added_at": a.created_at.isoformat() if a.created_at else None})
    ordered = dc.fair_order([i for i in items if i["active"]], f"{me}:{req.id}") + [i for i in items if not i["active"]]
    return {"requirement": req.to_dict(), "items": ordered,
            "counts": {**dc.counts([i["decision"] for i in items if i["active"]]),
                       "ended": sum(not i["active"] for i in items)},
            "measurement": measurement, "method": dc.METHOD}


@hub_bp.route('/recruiter/applications/<app_id>', methods=['PATCH', 'DELETE'])
@require_roles('Recruiter')
def application(app_id):
    app = Application.query.filter_by(id=app_id, recruiter_id=_me()).first()
    if not app:
        return _err("Not found", 404)
    if request.method == 'DELETE':
        db.session.delete(app)
    else:
        data = request.get_json() or {}
        if data.get('status') in ('new', 'shortlisted', 'not_selected'):
            app.status = data['status']
        if 'note' in data:
            app.note = (data.get('note') or '').strip()[:1000] or None
        app.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({"status": "ok"}), 200


@hub_bp.route('/recruiter/requirements/<req_id>/screen', methods=['POST'])
@require_roles('Recruiter')
def screen_batch(req_id):
    """Screening tasks for several candidates of one requirement (e.g. every borderline candidate: a retest)."""
    from app.routes.screening_routes import create_invite
    req = _own_requirement(req_id)
    if not req:
        return _err("Not found", 404)
    data = request.get_json() or {}
    ids = [i for i in dict.fromkeys(data.get('candidate_ids') or []) if isinstance(i, str)][:MAX_BATCH]
    if not ids:
        return _err("Choose the candidates.", 400)
    state = people.recruiter_state(_me())
    results = []
    for cid in ids:
        code, body = create_invite(_me(), request.user.get('role'), {
            "candidate_id": cid, "role_title": req.role_title, "job_description": data.get('job_description'),
            "competencies": list(req.levels), "required_level": req.min_cefr, "message": data.get('message')},
            state=state)
        results.append({"candidate_id": cid, "ok": code == 201, "error": body.get("error")})
        if code in (402, 403):
            break  # plan used up or contact paused: the rest would fail the same way
    return jsonify({"results": results, "sent": sum(r["ok"] for r in results)}), 200


# --- the opted-in pool (verified organisations) ------------------------------------------------------------------

def pool_items(recruiter_id, levels, general, seed, category=None):
    """Every opted-in candidate with a decision on the requirement, in fair order (never by score), with the
    roles their English fits (the same list the learner sees on their dashboard). With a job category, only
    candidates whose English fits at least one role of that category now."""
    from app.services import job_fit
    users = [u for u in people.visible_candidates() if u.get("role") in people.ADULT_LEARNERS]
    ids = [u["id"] for u in users]
    profiles, measurement = people.profiles(ids)
    decisions = {uid: dc.decide(profiles.get(uid), levels, general, measurement, LABELS) for uid in ids}
    items = []
    for u in users:
        p = profiles.get(u["id"]) or {}
        fit_profile = job_fit.profile_from(p, p.get("summary") or {})
        fit = job_fit.candidate_roles(fit_profile, u, category, 3)
        items.append({"candidate_id": u["id"], "name": u.get("full_name") or "Candidate", "role": u.get("role"),
                      "decision": decisions.get(u["id"]), "roles": fit["roles"], "goal": fit["goal"],
                      "own_category": fit["own_category_name"], "linkedin": bool(u.get("linkedin_url"))})
    items = [i for i in items if (i["decision"] or {}).get("overall") != "no_evidence"]
    if category:
        items = [i for i in items if any(r.get("status") in ("ready", "above") for r in i["roles"])]
    return dc.fair_order(items, seed), measurement


@hub_bp.route('/recruiter/pool', methods=['GET'])
@require_roles('Recruiter')
def pool():
    me = _me()
    state = people.recruiter_state(me)
    if not state["verified"]:
        return _err(people.BLOCK_MESSAGES["unverified"], 403, code="unverified")
    req = _own_requirement(request.args.get('requirement_id')) if request.args.get('requirement_id') else None
    levels = req.levels if req else {}
    general = _general_level(levels, req) if req else (request.args.get('level') if request.args.get('level') in LEVELS
                                                      else "B2")
    from app.services import job_fit
    category = request.args.get('category') or (req.catalogue_category if req else None) or None
    known = {c["id"] for c in job_fit.catalogue()["categories"]}
    category = category if category in known else None
    items, measurement = pool_items(me, levels, general, f"{me}:{req.id if req else 'pool'}", category)
    want = request.args.get('decision')
    shown = [i for i in items if not want or (i["decision"] or {}).get("overall") == want]
    try:
        page = max(1, int(request.args.get('page', 1)))
    except ValueError:
        page = 1
    return jsonify({"counts": dc.counts([i["decision"] for i in items]), "total": len(shown), "page": page,
                    "per_page": POOL_PAGE, "items": shown[(page - 1) * POOL_PAGE: page * POOL_PAGE],
                    "requirement": req.to_dict() if req else {"general_level": general},
                    "category": category,
                    "categories": [{"id": c["id"], "name": c["name"]} for c in job_fit.catalogue()["categories"]],
                    "measurement": measurement, "method": dc.METHOD,
                    "notice": "Only learners who chose to be visible to recruiters. They are grouped by the English "
                              "requirement and not ranked by score; within a group, verified and recent evidence "
                              "comes first."}), 200


# --- structured invitations (instead of free messages) ------------------------------------------------------------

def _expire(rows):
    now = datetime.utcnow()
    changed = False
    for inv in rows:
        if inv.status == 'pending' and inv.expires_at and inv.expires_at < now:
            inv.status, changed = 'expired', True
    if changed:
        db.session.commit()
    return rows


@hub_bp.route('/recruiter/invitations', methods=['GET', 'POST'])
@require_roles('Recruiter')
def recruiter_invitations():
    me = _me()
    if request.method == 'GET':
        rows = _expire(Invitation.query.filter_by(recruiter_id=me).order_by(Invitation.created_at.desc()).limit(200).all())
        cands = people.users([r.candidate_id for r in rows])
        return jsonify({"invitations": [{**r.to_dict(), "candidate_id": r.candidate_id,
                                         "candidate_name": (cands.get(r.candidate_id) or {}).get("full_name") or "Candidate",
                                         "contact": access.contact_of(me, cands.get(r.candidate_id))
                                         if r.kind == 'contact' and r.status == 'accepted' else None}
                                        for r in rows]}), 200
    data = request.get_json() or {}
    kind = data.get('kind')
    if kind not in ('reports', 'contact'):
        return _err("kind must be reports or contact", 400)
    state = people.recruiter_state(me)
    if not state["can_contact"]:
        return _err(people.BLOCK_MESSAGES[state["blocked_reason"]], 403, code=state["blocked_reason"])
    cid = (data.get('candidate_id') or '').strip()
    if not access.can_reach(me, cid):
        return _err("Candidate not found", 404)
    if Invitation.query.filter_by(recruiter_id=me, candidate_id=cid, kind=kind, status='pending').first():
        return _err("You already have an open request of this kind to this candidate.", 409)
    if access.accepted(me, cid, kind):
        return _err("The candidate has already accepted this request.", 409)
    if people.learner_inbox_full(cid):
        return _err("This learner has received the most invitations allowed this week. Try again later.", 429)
    req = _own_requirement(data.get('requirement_id')) if data.get('requirement_id') else None
    inv = Invitation(recruiter_id=me, candidate_id=cid, kind=kind, requirement_id=req.id if req else None,
                     role_title=(req.role_title if req else (data.get('role_title') or '').strip()[:120]) or None,
                     message=(data.get('message') or '').strip()[:300] or None,
                     expires_at=datetime.utcnow() + timedelta(days=INVITATION_DAYS))
    db.session.add(inv)
    db.session.commit()
    from app.routes.account_routes import notify
    org = (state.get("organisation") or {}).get("name") or state.get("name") or "A recruiter"
    what = "to see your full session reports" if kind == 'reports' else "for your contact details"
    notify(cid, "recruiter_requests", f"{org} asks {what}",
           [f"{org} asks {what}{' for the role ' + inv.role_title if inv.role_title else ''}.",
            "Nothing is shared until you accept. Check the organization first."], "/dashboard", "Review the request")
    return jsonify({"invitation": inv.to_dict()}), 201


@hub_bp.route('/recruiter/invitations/<inv_id>', methods=['DELETE'])
@require_roles('Recruiter')
def withdraw_invitation(inv_id):
    inv = Invitation.query.filter_by(id=inv_id, recruiter_id=_me()).first()
    if not inv:
        return _err("Not found", 404)
    if inv.status != 'pending':
        return _err("Only a request that is still waiting can be withdrawn.", 409)
    inv.status = 'withdrawn'
    db.session.commit()
    return jsonify({"invitation": inv.to_dict()}), 200


# --- the learner's side ------------------------------------------------------------------------------------------

def _recruiter_cards(ids):
    """What the learner sees about each recruiter: organization, verification, how active they are."""
    users = people.users(ids)
    since = datetime.utcnow() - timedelta(days=30)
    out = {}
    for rid in set(ids):
        out[rid] = {**people.recruiter_public(users.get(rid)),
                    "invitations_30d": Invitation.query.filter(Invitation.recruiter_id == rid,
                                                               Invitation.created_at >= since).count()
                    + ScreeningInvite.query.filter(ScreeningInvite.recruiter_id == rid,
                                                   ScreeningInvite.created_at >= since).count()}
    return out


@hub_bp.route('/student/invitations', methods=['GET'])
@require_roles(*LEARNERS)
def my_invitations():
    me = _me()
    rows = _expire(Invitation.query.filter(Invitation.candidate_id == me, Invitation.status != 'withdrawn')
                   .order_by(Invitation.created_at.desc()).limit(100).all())
    cards = _recruiter_cards([r.recruiter_id for r in rows])
    return jsonify({"invitations": [{**r.to_dict(), "recruiter_id": r.recruiter_id, "recruiter": cards[r.recruiter_id]}
                                    for r in rows]}), 200


@hub_bp.route('/student/invitations/<inv_id>/respond', methods=['POST'])
@require_roles(*LEARNERS)
def respond_invitation(inv_id):
    inv = Invitation.query.filter_by(id=inv_id, candidate_id=_me()).first()
    if not inv:
        return _err("Not found", 404)
    _expire([inv])
    if inv.status != 'pending':
        return _err("This request is no longer open.", 409)
    inv.status = 'accepted' if (request.get_json() or {}).get('accept') is True else 'declined'
    inv.responded_at = datetime.utcnow()
    db.session.commit()
    from app.routes.account_routes import notify
    what = "full session reports" if inv.kind == 'reports' else "contact details"
    notify(inv.recruiter_id, "request_responses", f"A candidate {inv.status} your request",
           [f"A candidate {inv.status} your request for their {what}"
            f"{' (' + inv.role_title + ')' if inv.role_title else ''}."], "/portal", "Open the portal")
    return jsonify({"invitation": inv.to_dict()}), 200


@hub_bp.route('/student/report-recruiter', methods=['POST'])
@require_roles(*LEARNERS)
def report_recruiter():
    """Report a recruiter who contacted the learner. Reports from several learners pause the recruiter."""
    me = _me()
    data = request.get_json() or {}
    rid = (data.get('recruiter_id') or '').strip()
    reason = data.get('reason')
    if reason not in REPORT_REASONS:
        return _err(f"reason must be one of {', '.join(REPORT_REASONS)}", 400)
    contacted = Invitation.query.filter_by(recruiter_id=rid, candidate_id=me).first() or \
        ScreeningInvite.query.filter_by(recruiter_id=rid, candidate_id=me).first()
    if not contacted:
        return _err("You can report a recruiter who contacted you.", 404)
    if RecruiterReport.query.filter_by(recruiter_id=rid, reporter_id=me, status='open').first():
        return _err("You have already reported this recruiter; an administrator will review it.", 409)
    rep = RecruiterReport(recruiter_id=rid, reporter_id=me, reason=reason,
                          detail=(data.get('detail') or '').strip()[:1000] or None, ref=(data.get('ref') or None))
    db.session.add(rep)
    # what the recruiter asked for is closed at once
    Invitation.query.filter_by(recruiter_id=rid, candidate_id=me, status='pending').update({"status": "declined"})
    db.session.commit()
    return jsonify({"report": rep.to_dict(), "message": "Thank you. An administrator will review this report."}), 201


def _signals_this_month(me):
    start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return InterestSignal.query.filter(InterestSignal.candidate_id == me, InterestSignal.created_at >= start).count()


@hub_bp.route('/student/opportunities', methods=['GET'])
@require_roles(*LEARNERS)
def opportunities():
    """Published requirement cards whose English requirement the learner meets or nearly meets (only learners who
    chose to be visible to recruiters; the learner decides whether to answer)."""
    me = _me()
    u = people.user(me) or {}
    if u.get("role") not in people.ADULT_LEARNERS:
        return jsonify({"opted_in": False, "allowed": False, "cards": []}), 200
    if u.get("recruiter_visible") is not True:
        return jsonify({"opted_in": False, "allowed": True, "cards": []}), 200
    now = datetime.utcnow()
    cards = JobRoleRequirement.query.filter(JobRoleRequirement.published.is_(True),
                                            db.or_(JobRoleRequirement.closes_at.is_(None),
                                                   JobRoleRequirement.closes_at > now)) \
        .order_by(JobRoleRequirement.updated_at.desc()).limit(200).all()
    profiles, measurement = people.profiles([me])
    mine = {s.requirement_id for s in InterestSignal.query.filter_by(candidate_id=me, withdrawn_at=None).all()}
    recruiters = _recruiter_cards([c.recruiter_id for c in cards])
    out = []
    for c in cards:
        d = dc.decide(profiles.get(me), c.levels, _general_level(c.levels, c), measurement, LABELS)
        if d["overall"] in ("below", "no_evidence") and c.id not in mine:
            continue
        if not recruiters[c.recruiter_id]["verified"]:
            continue  # cards stay visible only while the organisation is verified
        out.append({"id": c.id, "role_title": c.role_title, "organisation": c.org_name, "location": c.location,
                    "job_url": c.job_url, "closes_at": c.closes_at.isoformat() if c.closes_at else None,
                    "scale_levels": c.levels, "recruiter": recruiters[c.recruiter_id], "decision": d,
                    "interested": c.id in mine})
    return jsonify({"opted_in": True, "allowed": True, "cards": out, "signals_per_month": SIGNALS_PER_MONTH,
                    "signals_left": max(0, SIGNALS_PER_MONTH - _signals_this_month(me))}), 200


@hub_bp.route('/student/opportunities/<req_id>/interest', methods=['POST', 'DELETE'])
@require_roles(*LEARNERS)
def interest(req_id):
    me = _me()
    card = JobRoleRequirement.query.get(req_id)
    if not card or not card.is_open:
        return _err("This opportunity is closed.", 404)
    active = access.active_signal(req_id, me)
    if request.method == 'DELETE':
        if active:
            active.withdrawn_at = datetime.utcnow()
            db.session.commit()
        return jsonify({"interested": False}), 200
    u = people.user(me) or {}
    if u.get("role") not in people.ADULT_LEARNERS or u.get("recruiter_visible") is not True:
        return _err("Turn on 'visible to recruiters' first.", 403)
    if active:
        return jsonify({"interested": True}), 200
    if _signals_this_month(me) >= SIGNALS_PER_MONTH:
        return _err(f"You have used this month's {SIGNALS_PER_MONTH} interest signals.", 429)
    profiles, measurement = people.profiles([me])
    d = dc.decide(profiles.get(me), card.levels, _general_level(card.levels, card), measurement, LABELS)
    if d["overall"] in ("below", "no_evidence"):
        return _err("Your current evidence does not reach this role's English requirement yet.", 400)
    db.session.add(InterestSignal(requirement_id=req_id, candidate_id=me))
    app = Application.query.filter_by(requirement_id=req_id, candidate_id=me).first()
    if not app:
        db.session.add(Application(recruiter_id=card.recruiter_id, requirement_id=req_id, candidate_id=me,
                                   source='interest'))
    db.session.commit()
    return jsonify({"interested": True, "signals_left": max(0, SIGNALS_PER_MONTH - _signals_this_month(me))}), 201


# --- verification of credentials and PDF codes (public) ----------------------------------------------------------

@hub_bp.route('/public/verify/<code>', methods=['GET'])
def verify(code):
    import requests as rq
    from app.utils.auth_check import internal_headers
    try:
        res = rq.get(f"{people.LEARNING_SVC}/api/learning/internal/credentials/{code.strip().upper()[:20]}",
                     timeout=15, headers=internal_headers())
        body = res.json()
    except (rq.RequestException, ValueError):
        return _err("The verification service is not available.", 503)
    return jsonify(body), (200 if res.status_code == 200 else 404)


@hub_bp.route('/public/verify-key', methods=['GET'])
def verify_key():
    data = people._get(f"{people.LEARNING_SVC}/api/learning/public/credential-key")
    return (jsonify(data), 200) if data else _err("Not available", 503)
