"""Linguify plan catalogue (prices in LKR, thesis Section 4.10.4).

Each plan sets monthly allowances. "assessment" counts full three-part speaking assessments started;
"candidate_view" counts distinct candidates a recruiter opens in a calendar month.
None means unlimited (subject to fair use).
"""

PLANS = {
    "free": {
        "name": "Free", "audience": "learner", "price": 0, "billing": "none", "days": None,
        "limits": {"assessment": 1},
        "features": ["1 full speaking assessment a month", "IELTS band or CEFR level with feedback",
                     "Basic practice roadmap", "Join a teacher's class"],
    },
    "plus_monthly": {
        "name": "Learner Plus", "audience": "learner", "price": 990, "billing": "monthly", "days": 30,
        "limits": {"assessment": 12},
        "features": ["12 full assessments a month", "Criterion scores and fluency measures",
                     "Personalised roadmap and progress history", "Message your teacher"],
    },
    "plus_annual": {
        "name": "Learner Plus (annual)", "audience": "learner", "price": 9900, "billing": "annual", "days": 365,
        "limits": {"assessment": 12},
        "features": ["Everything in Learner Plus", "Two months free compared with monthly"],
    },
    "exam_pack": {
        "name": "IELTS Exam Pack", "audience": "learner", "price": 2490, "billing": "one-off", "days": 45,
        "limits": {"assessment": 20},
        "features": ["20 full IELTS-style assessments in 45 days", "For the final weeks before a test date",
                     "Criterion scores and roadmap"],
    },
    "institution": {
        "name": "Institution Licence", "audience": "teacher", "price": 250, "billing": "per learner per month",
        "days": 30, "min_seats": 30,
        "limits": {"assessment": 8},  # allowance given to each covered learner
        "features": ["Learner Plus features for every learner in your classes", "Class dashboard and messages",
                     "Minimum 30 learners; annual invoicing available"],
    },
    "recruiter_free": {
        "name": "Recruiter Starter", "audience": "recruiter", "price": 0, "billing": "none", "days": None,
        "limits": {"candidate_view": 5},
        "features": ["5 candidate profiles a month", "Verified speaking level and main weakness"],
    },
    "recruiter_pro": {
        "name": "Recruiter Pro", "audience": "recruiter", "price": 14900, "billing": "monthly", "days": 30,
        "limits": {"candidate_view": 100},
        "features": ["100 candidate profiles a month", "Experimental job-fit suggestions", "Search by email"],
    },
}

DEFAULT_PLAN = {"learner": "free", "teacher": "free", "recruiter": "recruiter_free"}
LEARNER_ROLES = {"School Student", "University Student", "Working Professional"}


def audience_of(role):
    if role in LEARNER_ROLES:
        return "learner"
    return {"Teacher": "teacher", "Recruiter": "recruiter"}.get(role, "learner")


def public_catalogue():
    return [{"code": code, **{k: v for k, v in plan.items()}} for code, plan in PLANS.items()]
