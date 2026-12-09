"""Calls to the identity and learning services in batches (one call for many learners, not one per learner),
and the trust rules for recruiters.

Trust rules (learner protection; scams in online recruitment: Vidros et al., 2017):
  - only a recruiter whose organisation an administrator verified may contact learners (screening tasks,
    requests for reports or contact details), browse the opted-in pool or publish requirement cards;
  - INVITES_PER_DAY invitations per recruiter per day, and a learner receives at most INCOMING_PER_WEEK new ones a
    week (the rest wait);
  - OPEN_REPORTS_BLOCK open reports from different learners stop a recruiter's invitations until an administrator
    has reviewed them.
"""
import os
import re
from datetime import datetime, timedelta

import requests

from app.utils.auth_check import internal_headers

IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")
LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")
ADULT_LEARNERS = ('University Student', 'Working Professional')
INVITES_PER_DAY = int(os.getenv("RECRUITER_INVITES_PER_DAY", "30"))
INCOMING_PER_WEEK = int(os.getenv("LEARNER_INVITES_PER_WEEK", "10"))
OPEN_REPORTS_BLOCK = int(os.getenv("RECRUITER_REPORTS_BLOCK", "3"))
TOKEN_RE = re.compile(r"(?:/p/)?([A-Za-z0-9_-]{16,40})/?(?:[?#].*)?$")


def _get(url, params=None, timeout=20):
    try:
        res = requests.get(url, timeout=timeout, headers=internal_headers(), params=params)
        return res.json() if res.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


def _post(url, body, timeout=60):
    try:
        res = requests.post(url, timeout=timeout, headers=internal_headers(), json=body)
        return res.json() if res.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


def user(user_id):
    return _get(f"{IDENTITY_SVC}/api/auth/user/{user_id}")


def users(ids):
    ids = list(dict.fromkeys(i for i in ids if i))
    out = {}
    for i in range(0, len(ids), 1000):
        out.update((_post(f"{IDENTITY_SVC}/api/auth/users/batch", {"ids": ids[i:i + 1000]}) or {}).get("users", {}))
    return out


def visible_candidates():
    """Adult learners who opted in to be seen by recruiters (one call)."""
    return (_get(f"{IDENTITY_SVC}/api/auth/users/candidates") or {}).get("users", [])


def by_share(token, what=None, viewer=None):
    params = {k: v for k, v in (("what", what), ("viewer", viewer)) if v}
    return _get(f"{IDENTITY_SVC}/api/auth/users/by-share/{token}", params)


def token_from(text):
    """A share token from a pasted link (https://.../p/<token>) or the bare token."""
    m = TOKEN_RE.search(str(text or "").strip())
    return m.group(1) if m else None


def profiles(ids):
    """{user_id: workplace profile + summary} and the measurement error, in one call per 2,000 learners."""
    ids = list(dict.fromkeys(i for i in ids if i))
    out, measurement = {}, None
    for i in range(0, len(ids), 2000):
        res = _post(f"{LEARNING_SVC}/api/learning/internal/profiles", {"user_ids": ids[i:i + 2000]}) or {}
        out.update(res.get("profiles", {}))
        measurement = res.get("measurement") or measurement
    if measurement is None:
        measurement = (_post(f"{LEARNING_SVC}/api/learning/internal/profiles", {"user_ids": []}) or {}).get("measurement")
    return out, measurement


def recruiter_state(recruiter_id):
    """Whether this recruiter may contact learners now, and why not."""
    from app.models import RecruiterReport, Invitation, ScreeningInvite
    u = user(recruiter_id) or {}
    org = u.get("organisation") or {}
    since = datetime.utcnow() - timedelta(days=1)
    today = Invitation.query.filter(Invitation.recruiter_id == recruiter_id, Invitation.created_at >= since).count() \
        + ScreeningInvite.query.filter(ScreeningInvite.recruiter_id == recruiter_id,
                                       ScreeningInvite.created_at >= since).count()
    reporters = {r.reporter_id for r in RecruiterReport.query.filter_by(recruiter_id=recruiter_id, status='open').all()}
    reason = None
    if not org.get("verified"):
        reason = "unverified"
    elif len(reporters) >= OPEN_REPORTS_BLOCK:
        reason = "under_review"
    elif today >= INVITES_PER_DAY:
        reason = "daily_limit"
    return {"organisation": org, "verified": bool(org.get("verified")), "can_contact": reason is None,
            "blocked_reason": reason, "invites_today": today, "invites_per_day": INVITES_PER_DAY,
            "open_reports": len(reporters), "name": u.get("full_name")}


BLOCK_MESSAGES = {
    "unverified": "Your organization has not been verified yet. Add its details under Organization; an administrator "
                  "verifies them before you can contact learners.",
    "under_review": "Learners have reported your invitations. They are paused until an administrator has reviewed them.",
    "daily_limit": f"You have sent today's {INVITES_PER_DAY} invitations. Please continue tomorrow.",
}


def learner_inbox_full(candidate_id):
    from app.models import Invitation, ScreeningInvite
    since = datetime.utcnow() - timedelta(days=7)
    n = Invitation.query.filter(Invitation.candidate_id == candidate_id, Invitation.created_at >= since).count() \
        + ScreeningInvite.query.filter(ScreeningInvite.candidate_id == candidate_id,
                                       ScreeningInvite.created_at >= since).count()
    return n >= INCOMING_PER_WEEK


def recruiter_public(u):
    """What a learner sees about a recruiter: name and organization with its verification."""
    org = (u or {}).get("organisation") or {}
    return {"name": (u or {}).get("full_name") or "A recruiter", "organisation": org.get("name"),
            "website": org.get("website"), "verified": bool(org.get("verified")),
            "domain_match": bool(org.get("domain_match")), "work_email": bool(org.get("work_email"))}
