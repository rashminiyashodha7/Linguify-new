"""Learner analytics built from the stored score records: sessions, the recent level, the improvement index
(thesis 3.6.5), per-criterion trends and professional achievements (thesis 3.6.6)."""
from collections import OrderedDict
from datetime import timedelta

CRITERIA = ("fluency_coherence", "lexical_resource", "grammar")
RECENT_SESSIONS = 3  # the "current level" is the mean of the last three assessments


def is_ielts(pathway):
    return str(pathway or "").upper() == "IELTS"


def round_half_band(x):
    fraction = x - int(x)
    if fraction < 0.25:
        return float(int(x))
    if fraction < 0.75:
        return int(x) + 0.5
    return float(int(x) + 1)


def fmt(score, pathway):
    return round_half_band(score) if is_ielts(pathway) else round(score, 1)


def level_of(score, pathway):
    cuts = ((8.5, "C2"), (7.0, "C1"), (5.5, "B2"), (4.0, "B1"), (3.0, "A2")) if is_ielts(pathway) else \
        ((85, "C2"), (70, "C1"), (55, "B2"), (40, "B1"), (20, "A2"))
    for cut, level in cuts:
        if score >= cut:
            return level
    return "A1"


def calculate_improvement(scores):
    if len(scores) < 2:
        return 0.0
    # Simple linear difference for now
    return round(scores[-1] - scores[0], 2)


def sessions_of(records):
    """Groups part records (oldest first) into assessment sessions with their mean score and criteria."""
    sessions = OrderedDict()
    for p in sorted(records, key=lambda r: r.timestamp):
        s = sessions.setdefault(p.session_id or p.id, {"session_id": p.session_id or p.id, "date": p.timestamp,
                                                       "parts": []})
        s["parts"].append(p)
    out = []
    for s in sessions.values():
        parts = s["parts"]
        pathway = parts[-1].pathway
        crit = {}
        for c in CRITERIA:
            vals = [float(p.criteria[c]) for p in parts if isinstance(p.criteria, dict)
                    and isinstance(p.criteria.get(c), (int, float))]
            if vals:
                crit[c] = round(sum(vals) / len(vals), 2)
        out.append({"session_id": s["session_id"], "date": s["date"], "pathway": pathway,
                    "raw": sum(p.effective_score for p in parts) / len(parts), "criteria": crit, "parts": parts})
    return out


def improvement_index(sessions):
    """Normalised gain (thesis Eq. 3.5): g = (latest - first) / (max - first), the share of the remaining
    distance to the top of the scale that the learner has covered. Negative when the learner declined."""
    if len(sessions) < 2:
        return None
    pathway = sessions[-1]["pathway"]
    top = 9.0 if is_ielts(pathway) else 100.0
    first, latest = sessions[0]["raw"], sessions[-1]["raw"]
    if first >= top:
        return None
    return {"value": round((latest - first) / (top - first), 3), "first": fmt(first, pathway),
            "latest": fmt(latest, pathway), "sessions": len(sessions),
            "formula": "g = (latest - first) / (maximum - first)"}


def recent_level(sessions):
    recent = sessions[-RECENT_SESSIONS:]
    raw = sum(s["raw"] for s in recent) / len(recent)
    crit = {}
    for c in CRITERIA:
        vals = [s["criteria"][c] for s in recent if c in s["criteria"]]
        if vals:
            crit[c] = round(sum(vals) / len(vals), 2)
    return raw, crit


def weakest_criterion(crit):
    return min(crit, key=crit.get) if crit else None


def achievements(sessions, records):
    """Professional, evidence-based milestones rather than points: each one reflects real practice or growth."""
    days = sorted({r.timestamp.date() for r in records})
    streak = best = 0
    prev = None
    for d in days:
        streak = streak + 1 if prev and d - prev == timedelta(days=1) else 1
        best = max(best, streak)
        prev = d
    pathway = sessions[-1]["pathway"] if sessions else "CEFR"
    full = sum(1 for s in sessions if {p.part for p in s["parts"]} >= {"part_1", "part_2", "part_3"})
    first_level = level_of(sessions[0]["raw"], pathway) if sessions else None
    best_level = max((level_of(s["raw"], pathway) for s in sessions), default=None,
                     key=lambda l: "A1 A2 B1 B2 C1 C2".split().index(l))
    items = [
        ("first_assessment", "First assessment", "Completed your first speaking assessment", len(sessions) >= 1),
        ("full_exam", "Full exam", "Completed all three parts in one session", full >= 1),
        ("five_sessions", "Regular practice", "Completed five assessments", len(sessions) >= 5),
        ("streak_3", "Three-day streak", f"Practised on three consecutive days (best: {best})", best >= 3),
        ("level_up", "Level up", f"Moved from {first_level} to {best_level}",
         bool(first_level and best_level and best_level != first_level and
              "A1 A2 B1 B2 C1 C2".split().index(best_level) > "A1 A2 B1 B2 C1 C2".split().index(first_level))),
        ("b2_reached", "Independent user", "Reached CEFR B2, the level many employers ask for",
         best_level in ("B2", "C1", "C2")),
    ]
    return [{"id": i, "title": t, "detail": d, "earned": bool(e)} for i, t, d, e in items], best
