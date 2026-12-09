"""Which learners a recruiter may reach, and what they may see: always the learner's own act of consent.

A recruiter may reach a learner who
  - opted in to be visible to recruiters (privacy card), or
  - gave the recruiter an active share link for this recruiter's requirement (an applicant), or
  - answered one of the recruiter's requirement cards with interest (and has not withdrawn it).
Full session reports: the learner's general setting (share_sessions) or an accepted 'reports' invitation from
this recruiter. Contact details: only an accepted 'contact' invitation from this recruiter.
"""
from app.models import Application, Invitation, InterestSignal, JobRoleRequirement
from app.services import people


def active_signal(requirement_id, candidate_id):
    return InterestSignal.query.filter_by(requirement_id=requirement_id, candidate_id=candidate_id,
                                          withdrawn_at=None).first()


def application_active(app):
    """(active, share) for one application: its link still open, or its interest not withdrawn."""
    if app.source == 'interest':
        return active_signal(app.requirement_id, app.candidate_id) is not None, None
    share = people.by_share(app.grant_token) if app.grant_token else None
    return bool(share and share.get("id") == app.candidate_id), share


def can_reach(recruiter_id, candidate_id, candidate=None, pool=True):
    """The learner's identity record when this recruiter may reach them, else None. pool=False leaves out the
    opted-in pool (an unverified recruiter may see only learners who applied to them)."""
    u = candidate or people.user(candidate_id)
    if not u or u.get("role") not in people.ADULT_LEARNERS or u.get("status") != "active":
        return None
    if pool and u.get("recruiter_visible") is True:
        return u
    for app in Application.query.filter_by(recruiter_id=recruiter_id, candidate_id=candidate_id).all():
        if application_active(app)[0]:
            return u
    own = [r.id for r in JobRoleRequirement.query.filter_by(recruiter_id=recruiter_id).all()]
    if own and InterestSignal.query.filter(InterestSignal.requirement_id.in_(own),
                                           InterestSignal.candidate_id == candidate_id,
                                           InterestSignal.withdrawn_at.is_(None)).first():
        return u
    return None


def accepted(recruiter_id, candidate_id, kind):
    return Invitation.query.filter_by(recruiter_id=recruiter_id, candidate_id=candidate_id, kind=kind,
                                      status='accepted').first() is not None


def reports_allowed(recruiter_id, candidate):
    return bool((candidate or {}).get("share_sessions")) or accepted(recruiter_id, (candidate or {}).get("id"), 'reports')


def contact_of(recruiter_id, candidate):
    """The learner's name and e-mail once they accepted this recruiter's contact request, else None."""
    if candidate and accepted(recruiter_id, candidate.get("id"), 'contact'):
        return {"name": candidate.get("full_name"), "email": candidate.get("email")}
    return None
