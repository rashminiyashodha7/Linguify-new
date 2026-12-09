"""Who the questions are for (learner audience) and what for (track): rules the generator and the gates share.

Audience follows the learner category of the thesis (secondary and tertiary learners, and working
professionals):
    School Student        -> secondary   topics from a teenager's own life now; nothing about jobs, money or
                                         adult life, and nothing that assumes school is over
    University Student    -> tertiary    student life, studies and future careers; no assumed spouse,
                                         children or full-time job
    Working Professional  -> workplace   adult and working life, with no knowledge of one company needed

Track:
    general    the IELTS-style three-part assessment (the level model of the thesis)
    workplace  a workplace / interview assessment in the same three-part frame, built from CEFR Companion Volume
               (2020) speaking scales (data/workplace_bank.json: "competencies") and scored on the same scale.
               Only for tertiary and workplace learners (never for school students).

audience_fit() is the extra Stage A gate "audience_fit": every question must suit the audience. Each rule is a
pattern, so the decision can be audited (tools/research/audience_report.py).
"""
import json
import os
import re

AUDIENCES = ("secondary", "tertiary", "workplace")
TRACKS = ("general", "workplace")
ROLE_AUDIENCE = {"School Student": "secondary", "University Student": "tertiary",
                 "Working Professional": "workplace"}
WORKPLACE_ROLES = ("University Student", "Working Professional")

WORKPLACE_BANK_PATH = os.getenv("WORKPLACE_BANK_JSON", os.path.join(os.path.dirname(__file__), "..", "..", "..",
                                                                    "data", "workplace_bank.json"))
WORKPLACE_BANK = json.load(open(WORKPLACE_BANK_PATH, encoding="utf-8"))
COMPETENCIES = WORKPLACE_BANK["competencies"]
PART_COMPETENCIES = WORKPLACE_BANK["part_competencies"]

# --- audience rules ------------------------------------------------------------------------------------------
# adult working life and money: not for secondary learners
ADULT_LIFE = re.compile(
    r"\b(your (job|boss|manager|employer|salary|colleagues?|workplace|office|company|mortgage|rent|bills|"
    r"taxes)|salary|salaries|wages?|mortgage|taxes|pension|retire\w*|employers?|employees?|colleagues?|"
    r"business trip|commut\w*|job interview|promotion|credit card|loan|invest\w*|stock market|parenting|"
    r"working day|full-time job|part-time job|your work)\b", re.I)
# questions that assume school is over: odd or unanswerable for a learner who is still at school
POST_SCHOOL = re.compile(
    r"\b(miss your (life at )?school|when you were (at|in) (high )?school|go back to school|your (old|former) school|"
    r"since you left school|after (you left|leaving) school|friends from school|"
    r"(was|were|did)\b[^?]{0,40}\b(at|in) (high |primary |secondary )?school)\b", re.I)
# presumes a family situation the learner may not have (fairness, any audience)
PRESUMES = re.compile(r"\byour (husband|wife|spouse|children|kids|son|daughter|boyfriend|girlfriend|partner)\b", re.I)

RULES = {
    "secondary": (("adult_life", ADULT_LIFE), ("assumes_school_is_over", POST_SCHOOL), ("presumes_family", PRESUMES)),
    "tertiary": (("presumes_family", PRESUMES),),
    "workplace": (("presumes_family", PRESUMES),),
}

PROMPT = {
    "secondary": ("The learner is a secondary-school student (about 12 to 18 years old). Use topics from their own "
                  "life now: school, studies, friends, family, hobbies, sport, technology, the local area, the "
                  "environment and future plans. Never ask about jobs, money, salaries or adult life, and never "
                  "assume the learner has finished school."),
    "tertiary": ("The learner is a university or college student. Use topics from student life, studies, campus, "
                 "part-time work, technology, society and future careers. Do not assume a spouse, children or a "
                 "full-time job."),
    "workplace": ("The learner is a working professional. Use topics from everyday adult and working life that need "
                  "no knowledge of a particular company or industry. Do not assume a spouse or children."),
}

WORKPLACE_PROMPT = (
    "This is a WORKPLACE and INTERVIEW speaking task: the kind of speaking a first-round job interview and everyday "
    "work need, at the target CEFR level. Keep it general enough for any field; a student can answer from studies, "
    "projects or part-time work. Register: polite, neutral-professional.")

WORKPLACE_PART_RULES = {
    "part_1": """Interview opener (CEFR scale: Interviewing and being interviewed). Exactly 4 short questions on
one topic about the candidate (background, studies or work, skills, goals), each ending with '?'. Use "job" or
"work", not "role".
JSON: {"topic": "...", "questions": ["...?", "...?", "...?", "...?"], "competencies": ["interview"]}""",
    "part_2": """Behavioural interview long turn (CEFR scale: Sustained monologue: describing experience). The cue
card starts with 'Describe a time when you' or 'Describe a ...' about work or studies, has exactly 3 bullet
points (the situation, what you did, the result) and a closing 'and explain ...' line.
JSON: {"topic": "...", "cue_card": "Describe ...", "bullets": ["...", "...", "..."], "closing": "and explain ...",
"competencies": ["experience", "<one of: cooperation, information_exchange, putting_a_case>"]}""",
    "part_3": """Workplace discussion as in a meeting (CEFR scales: Formal discussion (meetings); Sustained
monologue: putting a case). 4 analytical questions about teamwork, customers, communication, change or
decisions at work (why / how / should / compare), each ending with '?'.
JSON: {"topic": "...", "questions": ["...?", "...?", "...?", "...?"], "competencies": ["meetings", "putting_a_case"]}""",
}


def audience_of(role):
    return ROLE_AUDIENCE.get(role)


def workplace_allowed(role):
    return role in WORKPLACE_ROLES


def text_problems(text, audience):
    """The audience rules a question breaks (empty when it suits the audience or the audience is unknown)."""
    return [name for name, rx in RULES.get(audience, ()) if rx.search(text or "")]


def suits(text, audience):
    return not text_problems(text, audience)


def audience_fit(texts, audience):
    """Stage A gate: (passed, {question: [broken rules]}) over every question of a task."""
    problems = {t: p for t in texts if (p := text_problems(t, audience))}
    return not problems, problems


def competencies_for(part, task=None):
    """The CEFR workplace scales a workplace task gives evidence for. Part 1 is always the interview scale and
    Part 2 always describing experience (plus the task's own valid scales); Part 3 uses the task's own valid
    scales, else meetings and putting a case."""
    own = [c for c in (task or {}).get("competencies", []) or [] if c in COMPETENCIES]
    if part == "part_3":
        return list(dict.fromkeys(own or PART_COMPETENCIES[part]))
    return list(dict.fromkeys(PART_COMPETENCIES[part] + own))
