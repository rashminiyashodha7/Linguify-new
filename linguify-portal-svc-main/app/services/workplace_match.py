"""Workplace competency match for recruiters (purpose layer on top of the general level).

A role names the CEFR workplace speaking scales it needs (data/workplace_bank.json "competencies") at one CEFR
level. For every named scale the candidate is
    met           the scale's level (mean of the last answers that gave evidence for it) is at or above the level
    below         it is lower (the gap in levels is given)
    not_assessed  the candidate has no workplace answer for it yet
The match is reported per scale, never as one number, and it is indicative: a recruiter decides.
"""
import json
import os

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
BANK_PATH = os.getenv("WORKPLACE_BANK_JSON", os.path.join(os.path.dirname(__file__), "..", "..", "..", "data",
                                                          "workplace_bank.json"))
try:
    COMPETENCIES = json.load(open(BANK_PATH, encoding="utf-8"))["competencies"]
except (OSError, ValueError, KeyError):
    COMPETENCIES = {}
NOTICE = ("Indicative: speaking evidence from timed Linguify assessments (three criteria; pronunciation is estimated "
          "separately). It supports, and does not replace, the recruiter's own judgement.")


def valid(competencies):
    return [c for c in dict.fromkeys(competencies or []) if c in COMPETENCIES]


def competency_match(profile, required_level, competencies):
    """profile: the learning service's workplace profile. Returns None when the role names no scale."""
    competencies = valid(competencies)
    if not competencies or required_level not in LEVELS:
        return None
    have = {c["key"]: c for c in (profile or {}).get("competencies", [])}
    rows = []
    for key in competencies:
        got = have.get(key)
        if not got:
            rows.append({"key": key, "label": COMPETENCIES[key]["label"], "status": "not_assessed",
                         "required": required_level})
            continue
        gap = LEVELS.index(got["level"]) - LEVELS.index(required_level)
        rows.append({"key": key, "label": COMPETENCIES[key]["label"], "status": "met" if gap >= 0 else "below",
                     "required": required_level, "level": got["level"], "gap": gap, "answers": got.get("answers")})
    met = sum(r["status"] == "met" for r in rows)
    assessed = sum(r["status"] != "not_assessed" for r in rows)
    return {"required_level": required_level, "rows": rows, "met": met, "assessed": assessed, "total": len(rows),
            "all_met": met == len(rows), "notice": NOTICE}


def summary(profile):
    """The short workplace block shown in candidate lists."""
    if not profile:
        return None
    wp = profile.get("workplace")
    return {"general": profile.get("general"), "workplace": wp,
            "competencies": profile.get("competencies", []), "delivery": profile.get("delivery", []),
            "divergence": profile.get("divergence")}
