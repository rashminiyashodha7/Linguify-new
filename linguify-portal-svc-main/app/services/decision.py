"""Uncertainty-aware decisions on a role's English requirement, and the order candidates are shown in.

English is treated as a hurdle with a stated uncertainty, not a ranking signal (multiple-hurdle selection;
Schmidt & Hunter, 1998; De Corte, Lievens & Sackett, 2007). For each scale the role names:

  estimate  x = mean of the last answers on that scale (n of them), raw, on the learner's scale
  SE        = SEM / sqrt(n)        SEM: the learning service's test-retest estimate (measurement.py)
  cut       c = lower bound of the required CEFR level on that scale (the cut points of the level model)
  meets       x - z*SE >= c       the requirement is met beyond reasonable measurement error
  below       x + z*SE <  c       it is not met beyond reasonable measurement error
  borderline  otherwise           too close to call: retest (a screening task), do not reject
  not_assessed                    no answer gave evidence for this scale yet

z = BORDERLINE_Z (1.0: about 68 % two-sided; to be calibrated against expert raters, study E2). The overall
result is the weakest row (below > not assessed > borderline > meets). The recruiter decides; this is evidence
(EU AI Act, recruitment systems are high-risk: human oversight; GDPR art. 22).

Order (fair_order): candidates are never sorted by their English score. Within the same decision they are
ordered by the strength of the evidence (a verified screening task first), then how recent it is, then a
seeded random tie-break that changes daily, so the same people are not always at the top (fairness of
exposure, Singh & Joachims, 2018).
"""
import hashlib
import math
import os
from datetime import datetime

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
CUTS = {"IELTS": [0.0, 3.0, 4.0, 5.5, 7.0, 8.5], "CEFR": [0.0, 20.0, 40.0, 55.0, 70.0, 85.0]}
DEFAULT_SEM = {"IELTS": {"session": 0.5, "answer": 0.75}, "CEFR": {"session": 7.0, "answer": 10.0}}
BORDERLINE_Z = float(os.getenv("BORDERLINE_Z", "1.0"))
STALE_DAYS = 730
STATUS_RANK = {"meets": 0, "borderline": 1, "incomplete": 2, "below": 3, "no_evidence": 4}
METHOD = (f"Meets if estimate - {BORDERLINE_Z:g} x SE >= cut point of the required level; below if estimate + "
          f"{BORDERLINE_Z:g} x SE < cut point; borderline otherwise (retest). SE = SEM / sqrt(answers averaged). "
          "Candidates are not ranked by score.")
NEXT = {"meets": "Meets the English requirement: go on to the next stage (technical, interview).",
        "borderline": "Too close to call: send a screening task (retest) rather than rejecting.",
        "incomplete": "Not assessed on every scale yet: a screening task gives the missing evidence.",
        "below": "Below the stated requirement on at least one scale, beyond measurement error.",
        "no_evidence": "No assessment yet."}


def scale_of(pathway):
    return "IELTS" if "IELTS" in str(pathway or "").upper() else "CEFR"


def level_of(score, pathway):
    cuts = CUTS[scale_of(pathway)]
    level = "A1"
    for i, c in enumerate(cuts):
        if score >= c:
            level = LEVELS[i]
    return level


def sem_for(measurement, pathway, kind):
    m = ((measurement or {}).get(scale_of(pathway)) or {}).get(kind) or {}
    return float(m.get("sem") or DEFAULT_SEM[scale_of(pathway)][kind]), m.get("source", "provisional default")


def classify(raw, n_used, required, pathway, sem):
    se = sem / math.sqrt(max(1, n_used or 1))
    cut = CUTS[scale_of(pathway)][LEVELS.index(required)]
    lo, hi = raw - BORDERLINE_Z * se, raw + BORDERLINE_Z * se
    status = "meets" if lo >= cut else "below" if hi < cut else "borderline"
    rnd = 2 if scale_of(pathway) == "IELTS" else 1
    return {"status": status, "estimate": round(raw, rnd), "level": level_of(raw, pathway), "se": round(se, 3),
            "interval": [round(lo, rnd), round(hi, rnd)], "cut": cut, "required": required}


def _stale(iso):
    try:
        return (datetime.utcnow() - datetime.fromisoformat(str(iso)[:19])).days > STALE_DAYS
    except ValueError:
        return False


def decide(profile, scale_levels, general_level=None, measurement=None, labels=None):
    """profile: the learning service's workplace profile (with raw values); scale_levels: {scale: level}.
    Without scales, general_level is checked against the general level."""
    profile = profile or {}
    labels = labels or {}
    rows = []
    comps = {c["key"]: c for c in profile.get("competencies", [])}
    for key, required in (scale_levels or {}).items():
        if required not in LEVELS:
            continue
        c = comps.get(key)
        if not c or c.get("raw") is None:
            rows.append({"key": key, "label": labels.get(key, key), "status": "not_assessed", "required": required})
            continue
        sem, source = sem_for(measurement, c.get("pathway"), "answer")
        rows.append({"key": key, "label": labels.get(key, key), **classify(c["raw"], c.get("n_used"), required,
                                                                          c.get("pathway"), sem),
                     "answers": c.get("answers"), "verified_answers": c.get("verified_answers", 0),
                     "last_assessed": c.get("last_assessed"), "stale": _stale(c.get("last_assessed")),
                     "sem_source": source})
    g = profile.get("general")
    if not rows and general_level in LEVELS:
        if g and g.get("raw") is not None:
            sem, source = sem_for(measurement, g.get("pathway"), "session")
            rows.append({"key": "general", "label": "General speaking level",
                         **classify(g["raw"], g.get("n_used"), general_level, g.get("pathway"), sem),
                         "sessions": g.get("sessions"), "last_assessed": g.get("last_assessed"),
                         "stale": _stale(g.get("last_assessed")), "sem_source": source})
        else:
            rows.append({"key": "general", "label": "General speaking level", "status": "not_assessed",
                         "required": general_level})
    statuses = [r["status"] for r in rows]
    if not rows or all(s == "not_assessed" for s in statuses):
        overall = "no_evidence" if not (g or profile.get("workplace")) else "incomplete"
    elif "below" in statuses:
        overall = "below"
    elif "not_assessed" in statuses:
        overall = "incomplete"
    elif "borderline" in statuses:
        overall = "borderline"
    else:
        overall = "meets"
    ev = profile.get("evidence") or {}
    assessed = [r for r in rows if r["status"] != "not_assessed"]
    verified = bool(assessed) and all(r.get("verified_answers", 0) > 0 for r in assessed if r["key"] != "general")
    return {"overall": overall, "rows": rows, "next_step": NEXT[overall], "z": BORDERLINE_Z, "method": METHOD,
            "evidence": {"kind": "verified screening" if verified and ev.get("screening_sessions") else "practice",
                         "sessions": ev.get("sessions", 0), "screening_sessions": ev.get("screening_sessions", 0),
                         "last_assessed": ev.get("last_assessed"),
                         "stale": _stale(ev.get("last_assessed")) if ev.get("last_assessed") else False},
            "general": {k: g.get(k) for k in ("level", "score", "pathway", "sessions")} if g else None,
            "workplace": {k: profile["workplace"].get(k) for k in ("level", "score", "pathway", "sessions")}
            if profile.get("workplace") else None}


def evidence_rank(decision):
    ev = (decision or {}).get("evidence") or {}
    if ev.get("screening_sessions"):
        return 0
    return 1 if ev.get("sessions", 0) >= 3 else 2


def recency_rank(decision):
    last = ((decision or {}).get("evidence") or {}).get("last_assessed")
    if not last:
        return 3
    try:
        days = (datetime.utcnow() - datetime.fromisoformat(str(last)[:19])).days
    except ValueError:
        return 3
    return 0 if days <= 90 else 1 if days <= 365 else 2


def fair_order(items, seed, decision_of=lambda x: x.get("decision"), id_of=lambda x: x.get("candidate_id")):
    """Decision first, then evidence strength, then recency, then a daily seeded random tie-break."""
    day = datetime.utcnow().strftime("%Y-%m-%d")

    def key(x):
        d = decision_of(x) or {}
        tie = hashlib.sha256(f"{seed}:{day}:{id_of(x)}".encode()).hexdigest()
        return STATUS_RANK.get(d.get("overall"), 5), evidence_rank(d), recency_rank(d), tie
    return sorted(items, key=key)


def counts(decisions):
    out = {k: 0 for k in ("meets", "borderline", "incomplete", "below", "no_evidence")}
    for d in decisions:
        out[(d or {}).get("overall", "no_evidence")] = out.get((d or {}).get("overall", "no_evidence"), 0) + 1
    out["total"] = len(decisions)
    return out
