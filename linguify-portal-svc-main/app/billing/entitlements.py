"""Works out which plan applies to a user, what it allows, and how much has been used."""
import os
from datetime import datetime
import requests
from app.models import db, Classroom
from app.billing.models import Subscription, UsageEvent
from app.billing.plans import PLANS, DEFAULT_PLAN, audience_of
from app.utils.auth_check import internal_headers

IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")


def month_start(now):
    return datetime(now.year, now.month, 1)


def active_subscription(user_id, now=None):
    now = now or datetime.utcnow()
    return (Subscription.query.filter(Subscription.user_id == user_id, Subscription.status == 'active',
                                      Subscription.period_end > now)
            .order_by(Subscription.period_end.desc()).first())


def institution_cover(user_id, now=None):
    """The institution licence that covers this learner through one of their classes, if any."""
    try:
        res = requests.get(f"{IDENTITY_SVC}/api/auth/user/{user_id}/classes", timeout=5, headers=internal_headers())
        codes = res.json().get("class_codes", []) if res.status_code == 200 else []
    except requests.RequestException:
        codes = []
    if not codes:
        return None
    teachers = {c.teacher_id for c in Classroom.query.filter(Classroom.class_code.in_(codes)).all()}
    for teacher_id in teachers:
        sub = active_subscription(teacher_id, now)
        if sub and sub.plan_code == 'institution':
            return sub
    return None


def pilot_no_limits():
    """Pilot period (portal .env PILOT_NO_LIMITS=true): plans, prices and upgrade buttons work as usual (payments in
    demonstration mode), but no allowance blocks anyone: learners take as many assessments as they like and
    recruiters open and screen as many candidates as they need. Every use is still recorded, so the pilot can be
    measured. Set it to false and restart to apply the plan allowances."""
    return os.getenv("PILOT_NO_LIMITS", "false").strip().lower() in ("1", "true", "yes", "on")


def entitlement(user_id, role, now=None):
    now = now or datetime.utcnow()
    audience = audience_of(role)
    sub = active_subscription(user_id, now)
    if sub:
        code, ends = sub.plan_code, sub.period_end
        # Monthly plans and packs count from the start of the paid period; annual plans reset each month
        long_plan = (sub.period_end - sub.period_start).days > 45
        window_start = max(sub.period_start, month_start(now)) if long_plan else sub.period_start
    else:
        code, window_start, ends = DEFAULT_PLAN[audience], month_start(now), None
    limits = dict(PLANS[code]["limits"])
    source = "own"
    if audience == "learner" and code == "free":
        cover = institution_cover(user_id, now)
        if cover:
            code, limits, ends, source = "institution", dict(PLANS["institution"]["limits"]), cover.period_end, "institution"
            window_start = max(cover.period_start, month_start(now))
    used = {}
    for kind in limits:
        q = UsageEvent.query.filter(UsageEvent.user_id == user_id, UsageEvent.kind == kind,
                                    UsageEvent.created_at >= window_start)
        used[kind] = q.with_entities(UsageEvent.ref).distinct().count() if kind == "candidate_view" else q.count()
    return {
        "user_id": user_id, "plan_code": code, "plan_name": PLANS[code]["name"], "source": source,
        "limits": limits, "used": used,
        "remaining": {k: (None if v is None else max(0, v - used[k])) for k, v in limits.items()},
        "renews_or_ends": ends.isoformat() if ends else None, "window_start": window_start.isoformat(),
        "pilot": pilot_no_limits(),
    }


def consume(user_id, role, kind, ref=None):
    """Records one use if the plan allows it. A recruiter re-opening the same candidate is not charged again."""
    ent = entitlement(user_id, role)
    if kind not in ent["limits"]:
        return False, ent
    if kind == "candidate_view" and ref and UsageEvent.query.filter(
            UsageEvent.user_id == user_id, UsageEvent.kind == kind, UsageEvent.ref == ref,
            UsageEvent.created_at >= datetime.fromisoformat(ent["window_start"])).first():
        return True, ent
    remaining = ent["remaining"][kind]
    if remaining is not None and remaining <= 0 and not ent.get("pilot"):
        return False, ent
    db.session.add(UsageEvent(user_id=user_id, kind=kind, ref=ref))
    db.session.commit()
    return True, entitlement(user_id, role)
