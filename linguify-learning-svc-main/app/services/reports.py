"""Score history and session reports: what the learner, a recruiter (with the learner's consent) and the holder of
the learner's profile link may see of the stored score records.

Two layers, kept apart on purpose:
  - the score history (date, score, level, criteria of every session): the whole record from the first session,
    for every track. It is the learner's own data, it is what the charts and the improvement index are built on,
    and it holds no answers.
  - the session report (each part's question, the answer as heard, corrections, model answer, vocabulary,
    delivery profile, feedback): only for sessions of the last REPORT_WINDOW_DAYS days. Two years is the period
    the IELTS partners recommend for relying on a speaking result (language attrition), so an older answer no
    longer describes how the learner speaks; and the answers are personal data whose use should be limited in
    time (storage limitation, Sri Lanka PDPA No. 9 of 2022 s. 9; GDPR art. 5(1)(e)). Older sessions keep their
    scores in the history; their answers stay in the database for the learner's data requests and the admin
    console, but are not shown in reports.
  - the downloadable full report details at most PDF_MAX_SESSIONS sessions (the most recent ones in the window);
    every session is still listed with its scores. A portfolio shows representative recent work, not all of it,
    and a report longer than about forty pages is no longer read. Each session's own report can be downloaded
    separately.
"""
from datetime import datetime

from app.services import analytics_service as an
from app.services import workplace as wpl

REPORT_WINDOW_DAYS = 730
PDF_MAX_SESSIONS = 12
TRACKS = ("general", "workplace")


def part_view(p):
    return {"id": p.id, "part": p.part, "score": p.effective_score, "ai_score": p.score,
            "reviewed": p.reviewed_score is not None, "review_note": p.review_note,
            "review": {"score": p.reviewed_score, "ai_score": p.score, "note": p.review_note,
                       "at": p.reviewed_at.isoformat() if p.reviewed_at else None,
                       "by": (p.review_detail or {}).get("reviewer_name"),
                       "request_id": (p.review_detail or {}).get("request_id")} if p.reviewed_at else None,
            "needs_review": bool(p.needs_review) and p.reviewed_score is None,
            "weakness": p.weakness, "criteria": p.criteria, "metrics": p.metrics, "question": p.question,
            "transcript": p.transcript, "feedback": p.feedback, "next_step": p.next_step, "flags": p.flags or [],
            "score_spread": p.score_spread, "audit": p.audit, "coaching": p.coaching,
            "timestamp": p.timestamp.isoformat()}


def detail_available(when, now=None):
    return ((now or datetime.utcnow()) - when).days <= REPORT_WINDOW_DAYS


def _first_day(records):
    return min(r.timestamp for r in records).date() if records else None


def session_row(s, n, first_day, track):
    """One session in the history: scores only, no answers."""
    parts = s["parts"]
    pathway = s["pathway"]
    return {
        "session_id": s["session_id"], "n": n, "track": track,
        "date": s["date"].strftime("%Y-%m-%d"), "time": s["date"].isoformat(),
        "day": (s["date"].date() - first_day).days + 1 if first_day else 1,
        "score": an.fmt(s["raw"], pathway), "level": an.level_of(s["raw"], pathway), "pathway": pathway,
        "parts_completed": len(parts), "parts": [p.part for p in parts],
        "complete": {p.part for p in parts} >= {"part_1", "part_2", "part_3"},
        "criteria": s["criteria"],
        "weaknesses": [p.weakness for p in parts if p.weakness],
        "pending_review": sum(1 for p in parts if p.needs_review and p.reviewed_score is None),
        "reviewed": any(p.reviewed_score is not None for p in parts),
        "screening": any(isinstance(p.audit, dict) and p.audit.get("screening_id") for p in parts),
        "detail_available": detail_available(s["date"]),
    }


def track_block(records, track, first_day):
    """Level, criteria, improvement index and the complete session history of one track, or None."""
    sessions = an.sessions_of(records)
    if not sessions:
        return None
    pathway = sessions[-1]["pathway"]
    raw, crit = an.recent_level(sessions)
    rows = [session_row(s, i, first_day, track) for i, s in enumerate(sessions, 1)]
    return {
        "track": track, "pathway": pathway, "sessions": len(sessions),
        "latest_overall_score": rows[-1]["score"],
        "current_level_score": an.fmt(raw, pathway), "current_level": an.level_of(raw, pathway),
        "criteria": crit, "weakest_criterion": an.weakest_criterion(crit),
        "improvement_index": an.improvement_index(sessions),
        "first_date": rows[0]["date"], "last_date": rows[-1]["date"],
        "history": rows,  # oldest to newest, every session
    }


def history(every, focus=None):
    """Both tracks' blocks and which one to show first: the only one there is, or, with both, the workplace track
    for a learner whose goal is workplace or interview speaking."""
    general, workplace = wpl.split(every)
    first_day = _first_day(every)
    tracks = {t: b for t, b in (("general", track_block(general, "general", first_day)),
                                ("workplace", track_block(workplace, "workplace", first_day))) if b}
    if len(tracks) == 2:
        default = "workplace" if focus in ("workplace", "interview") else "general"
    else:
        default = next(iter(tracks), "general")
    return {"tracks": tracks, "default_track": default, "report_window_days": REPORT_WINDOW_DAYS,
            "pdf_max_sessions": PDF_MAX_SESSIONS}


def session_report(every, session_id):
    """One session in full: every part with its question, answer, corrections, model answer and scores. None
    when the learner has no such session. Outside the window the parts keep only their scores."""
    parts = [r for r in every if r.session_id == session_id]
    if not parts:
        return None
    track = wpl.track_of(parts[0])
    same_track = [r for r in every if wpl.track_of(r) == track]
    sessions = an.sessions_of(same_track)
    idx = next(i for i, s in enumerate(sessions) if s["session_id"] == session_id)
    s = sessions[idx]
    row = session_row(s, idx + 1, _first_day(every), track)
    pathway = s["pathway"]
    audit = next((p.audit for p in s["parts"] if isinstance(p.audit, dict)), {}) or {}
    out = {**row, "criteria": s["criteria"], "metrics": s["metrics"],
           "target_level": audit.get("target_level"), "audience": audit.get("audience"),
           "report_window_days": REPORT_WINDOW_DAYS, "sessions_in_track": len(sessions)}
    order = {"part_1": 1, "part_2": 2, "part_3": 3}
    ordered = sorted(s["parts"], key=lambda p: (order.get(p.part, 9), p.timestamp))
    if row["detail_available"]:
        out["parts"] = [{**part_view(p), "level": an.level_of(p.effective_score, pathway),
                         "score": an.fmt(p.effective_score, pathway),
                         "competencies": wpl.competencies_of(p) if track == "workplace" else []} for p in ordered]
    else:
        out["parts"] = [{"id": p.id, "part": p.part, "score": an.fmt(p.effective_score, pathway),
                         "level": an.level_of(p.effective_score, pathway), "criteria": p.criteria,
                         "reviewed": p.reviewed_score is not None, "timestamp": p.timestamp.isoformat()}
                        for p in ordered]
    return out


def reports_for_pdf(every, track, block):
    """The detailed sessions of the full report: the most recent PDF_MAX_SESSIONS of the track in the window."""
    rows = [r for r in block["history"] if r["detail_available"]][-PDF_MAX_SESSIONS:]
    return [session_report(every, r["session_id"]) for r in reversed(rows)]
