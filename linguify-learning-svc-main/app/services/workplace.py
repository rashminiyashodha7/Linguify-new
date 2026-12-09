"""Purpose layer on top of the general level model: tracks, goal progress and the workplace speaking profile.

Track of a score record: audit["track"] ("general" or "workplace", stored by the assessment service; records
from before the workplace track have none and are general). The general level model (level_policy), the
dashboard level, the recruiter's general level and the improvement index use general records only, so a
workplace session never moves the general level. The workplace profile uses workplace records only.

Competencies: the CEFR Companion Volume (2020) speaking scales a workplace task gives evidence for
(data/workplace_bank.json). A competency's level is the mean of its last COMPETENCY_WINDOW part scores, on the
learner's own scale, converted with the same cut points as the general level.

Goal progress: the target CEFR level's cut point against the current level (mean of the last sessions), and
the pace from a least-squares line through the general sessions of the last PACE_DAYS days.
"""
from datetime import date, datetime

from app.services import analytics_service as an
from app.services import level_policy as lp

COMPETENCY_WINDOW = 2
WORKPLACE_WINDOW = 2
PACE_DAYS = 120
PACE_MIN_SESSIONS = 3
PACE_MIN_SPAN_DAYS = 14
DEFAULT_PART_COMPETENCIES = {"part_1": ["interview"], "part_2": ["experience"], "part_3": ["meetings", "putting_a_case"]}
STATUS_ORDER = ("focus", "developing", "good")


def track_of(record):
    audit = record.audit if isinstance(record.audit, dict) else {}
    return "workplace" if audit.get("track") == "workplace" else "general"


def split(records):
    general = [r for r in records if track_of(r) == "general"]
    return general, [r for r in records if track_of(r) == "workplace"]


def general_records(records):
    """The records of the general level model; a learner with only workplace records keeps them all, so the
    services that need some record (roadmap) still work."""
    general, _ = split(records)
    return general or list(records)


def _fmt(score, pathway):
    return an.fmt(score, pathway)


def _mean(xs):
    return sum(xs) / len(xs) if xs else None


def _sd(xs):
    if len(xs) < 2:
        return None
    m = _mean(xs)
    return (sum((x - m) ** 2 for x in xs) / (len(xs) - 1)) ** 0.5


def competencies_of(record):
    audit = record.audit if isinstance(record.audit, dict) else {}
    comps = audit.get("competencies")
    if isinstance(comps, list) and comps:
        return [c for c in comps if isinstance(c, str)]
    return DEFAULT_PART_COMPETENCIES.get(record.part, [])


def delivery_summary(parts):
    """Per delivery indicator, the most frequent status over the parts (a tie goes to the weaker status)."""
    counts = {}
    for p in parts:
        coaching = p.coaching if isinstance(p.coaching, dict) else {}
        for d in coaching.get("delivery") or []:
            if isinstance(d, dict) and d.get("status") in STATUS_ORDER:
                counts.setdefault(d.get("name"), []).append(d["status"])
    out = []
    for name, statuses in counts.items():
        best = max(STATUS_ORDER, key=lambda s: (statuses.count(s), -STATUS_ORDER.index(s)))
        out.append({"name": name, "status": best, "answers": len(statuses)})
    return out


def is_screening(record):
    """An answer to a recruiter's screening task: unseen, job-specific questions, one attempt (verified evidence)."""
    return isinstance(record.audit, dict) and bool(record.audit.get("screening_id"))


def evidence_of(records):
    """How strong the evidence behind the levels is: practice sessions, verified screening sessions, dates."""
    sessions = an.sessions_of(records)
    screening = {s["session_id"] for s in sessions if any(is_screening(p) for p in s["parts"])}
    return {"sessions": len(sessions), "screening_sessions": len(screening),
            "practice_sessions": len(sessions) - len(screening),
            "first_assessed": sessions[0]["date"].isoformat() if sessions else None,
            "last_assessed": sessions[-1]["date"].isoformat() if sessions else None}


def workplace_profile(records):
    """General level, workplace level, competency levels and delivery for one learner (recruiter view, the
    learner's own card and the public profile). "raw" values are unrounded (for decisions near a cut point);
    "n_used" is how many sessions or answers the estimate averages (for its standard error)."""
    general, wp = split(records)
    out = {"general": None, "workplace": None, "competencies": [], "delivery": [], "divergence": None,
           "evidence": evidence_of(records)}
    g_sessions = an.sessions_of(general)
    if g_sessions:
        pathway = g_sessions[-1]["pathway"]
        raw, crit = an.recent_level(g_sessions)
        recent = [s["raw"] for s in g_sessions[-an.RECENT_SESSIONS:]]
        out["general"] = {"pathway": pathway, "score": _fmt(raw, pathway), "raw": round(raw, 3),
                          "level": an.level_of(raw, pathway), "n_used": len(recent),
                          "criteria": crit, "sessions": len(g_sessions),
                          "last_assessed": g_sessions[-1]["date"].isoformat(),
                          "spread": _fmt(_sd(recent), pathway) if _sd(recent) is not None else None}
    w_sessions = an.sessions_of(wp)
    if w_sessions:
        pathway = w_sessions[-1]["pathway"]
        recent = w_sessions[-WORKPLACE_WINDOW:]
        raw = _mean([s["raw"] for s in recent])
        out["workplace"] = {"pathway": pathway, "score": _fmt(raw, pathway), "raw": round(raw, 3),
                            "level": an.level_of(raw, pathway), "n_used": len(recent),
                            "sessions": len(w_sessions),
                            "complete_sessions": sum(1 for s in w_sessions if len(s["parts"]) >= 3),
                            "screenings": len({(p.audit or {}).get("screening_id") for p in wp
                                               if isinstance(p.audit, dict) and p.audit.get("screening_id")}),
                            "last_assessed": w_sessions[-1]["date"].isoformat()}
        by_comp = {}
        for p in sorted(wp, key=lambda r: r.timestamp):
            for c in competencies_of(p):
                by_comp.setdefault(c, []).append(p)
        for c, parts in by_comp.items():
            last = parts[-COMPETENCY_WINDOW:]
            score = _mean([p.effective_score for p in last])
            out["competencies"].append({"key": c, "score": _fmt(score, pathway), "raw": round(score, 3),
                                        "level": an.level_of(score, pathway), "pathway": pathway,
                                        "answers": len(parts), "n_used": len(last),
                                        "verified_answers": sum(1 for p in parts if is_screening(p)),
                                        "last_assessed": parts[-1].timestamp.isoformat()})
        out["competencies"].sort(key=lambda x: x["key"])
        out["delivery"] = delivery_summary(w_sessions[-1]["parts"])
        if out["general"]:
            out["divergence"] = lp.LEVELS.index(out["workplace"]["level"]) - lp.LEVELS.index(out["general"]["level"])
    return out


def _pace_per_week(sessions, today):
    """Least-squares change per week over the recent general sessions, or None without enough evidence."""
    pts = [((s["date"].date() if isinstance(s["date"], datetime) else s["date"]), s["raw"]) for s in sessions]
    pts = [(d, y) for d, y in pts if (today - d).days <= PACE_DAYS]
    if len(pts) < PACE_MIN_SESSIONS or (pts[-1][0] - pts[0][0]).days < PACE_MIN_SPAN_DAYS:
        return None
    xs = [(d - pts[0][0]).days / 7 for d, _ in pts]
    ys = [y for _, y in pts]
    mx, my = _mean(xs), _mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else None


def goal_progress(goal, state, sessions, pathway, today=None):
    """Where the learner stands against their own goal. goal: the identity record (goal, target_level,
    target_date). Statuses: no_target, not_assessed, reached, on_track, at_risk, need_more_sessions,
    in_progress (no date), date_passed."""
    today = today or date.today()
    goal = goal or {}
    target = goal.get("target_level")
    raw_date = goal.get("target_date")
    when = date.fromisoformat(raw_date[:10]) if isinstance(raw_date, str) and raw_date else None
    out = {"goal": goal.get("goal"), "focus": goal.get("focus"), "target_level": target,
           "target_date": when.isoformat() if when else None, "pathway": pathway}
    if target not in lp.LEVELS:
        return {**out, "status": "no_target"}
    if not state or state.get("status") != "active":
        return {**out, "status": "not_assessed"}
    cuts = lp.CUTS[lp.scale(pathway)]
    target_score = cuts[lp.LEVELS.index(target)]
    current = state["current_score"]
    gap = target_score - current
    out.update({"target_score": _fmt(target_score, pathway), "current_level": state["current_level"],
                "current_score": current, "gap": round(gap, 2)})
    if gap <= 0:
        return {**out, "status": "reached"}
    pace = _pace_per_week(sessions, today)
    out["pace_per_week"] = round(pace, 3) if pace is not None else None
    if pace is not None and pace > 0:
        out["weeks_at_this_pace"] = round(gap / pace, 1)
    if when is None:
        return {**out, "status": "in_progress" if pace is not None else "need_more_sessions"}
    weeks_left = (when - today).days / 7
    out["weeks_left"] = round(weeks_left, 1)
    if weeks_left <= 0:
        return {**out, "status": "date_passed"}
    out["needed_per_week"] = round(gap / weeks_left, 3)
    if pace is None:
        return {**out, "status": "need_more_sessions"}
    return {**out, "status": "on_track" if pace >= gap / weeks_left else "at_risk"}


def goal_context(goal, progress):
    """One paragraph for the roadmap prompt: the learner's own goal and how far they are from it."""
    if not goal or not goal.get("goal"):
        return ""
    text = f"The learner's own goal: {goal['goal']}"
    if goal.get("target_level"):
        text += f", reaching CEFR {goal['target_level']}"
        if goal.get("target_date"):
            text += f" by {goal['target_date'][:10]}"
    text += "."
    status = (progress or {}).get("status")
    if status in ("on_track", "at_risk", "reached"):
        text += {"on_track": " They are on track.", "at_risk": " At the current pace they will not reach it in "
                 "time, so the plan is more intensive.", "reached": " They have reached it; aim one level higher."}[status]
    if goal.get("focus") in ("workplace", "interview"):
        text += (" Include workplace and interview speaking: introducing themselves, describing experience with "
                 "a situation, action and result, answering follow-up questions and taking part in a meeting.")
    elif goal.get("focus") == "exam":
        text += " Practise the IELTS Speaking format and timing."
    elif goal.get("focus") == "school":
        text += " Use school-life topics suitable for a secondary-school learner."
    return text
