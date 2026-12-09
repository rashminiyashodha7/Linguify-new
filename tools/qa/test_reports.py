"""Offline check of the score history and the session reports (learning service; no database, no services).

usage (from "Linguify new"):
  linguify-learning-svc-main\\.venv\\Scripts\\python.exe tools\\qa\\test_reports.py [--pdf-dir some\\folder]
"""
import argparse
import os
import sys
from datetime import datetime, timedelta
from types import SimpleNamespace

SVC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-learning-svc-main")
sys.path.insert(0, os.path.abspath(SVC))
from app.services import reports, analytics_service as an  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--pdf-dir")
a = ap.parse_args()
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))


COACHING = {
    "segments": [{"text": "I ", "kind": "plain"}, {"text": "has worked", "kind": "error", "correction": 0},
                 {"text": " in a bank for three years & I like ", "kind": "plain"},
                 {"text": "custmer", "kind": "unclear"}, {"text": " service.", "kind": "plain"}],
    "corrections": [{"original": "has worked", "corrected": "have worked", "type": "grammar",
                     "explanation": "“I” takes “have”.", "meaning_impact": False}],
    "model_answer": "I have worked in a bank for three years, mainly in customer service.",
    "model_answer_level": "B2",
    "vocabulary": [{"item": "handle a complaint", "meaning": "deal with it", "example": "I handled complaints daily.",
                    "situation": "Interviews", "used_by_learner": False}],
    "delivery": [{"name": "confidence", "status": "good", "evidence": {"speech_rate_wpm": 120,
                  "pauses_per_minute": 4, "fillers_per_minute": 1}},
                 {"name": "accuracy", "status": "developing", "evidence": {"errors": 1, "errors_per_100_words": 3}}],
    "unanswered": [],
}


def rec(uid, sid, part, score, when, track="general", pathway="IELTS"):
    return SimpleNamespace(
        id=f"{sid}-{part}", user_id=uid, session_id=sid, part=part, score=score, reviewed_score=None,
        effective_score=score, pathway=pathway, weakness="Grammar range", timestamp=when,
        criteria={"fluency_coherence": score, "lexical_resource": score - 0.5, "grammar": score - 0.5},
        metrics={"word_count": 90, "speech_rate_wpm": 118, "silent_pauses": 4, "filled_pauses": 2,
                 "speaking_seconds": 50},
        question="Tell me about your current job.\nWhat do you enjoy about it?", transcript="I has worked in a bank.",
        feedback="Clear answer with a few grammar slips.", next_step="Practise the present perfect.", flags=[],
        audit={"track": track, "target_level": "B2", "competencies": ["interview"] if track == "workplace" else None,
               "intelligibility": {"label": "Clear"}},
        score_spread=0.2, needs_review=False, review_note=None, coaching=COACHING)


now = datetime.utcnow()
records = []
# an old general session (outside the window), then general sessions every few days, then workplace sessions
old = now - timedelta(days=reports.REPORT_WINDOW_DAYS + 40)
for part, sc in (("part_1", 5.0), ("part_2", 5.0), ("part_3", 5.5)):
    records.append(rec("u1", "s-old", part, sc, old + timedelta(minutes=5 * int(part[-1]))))
for i in range(15):
    when = now - timedelta(days=60 - 3 * i)
    for part in ("part_1", "part_2", "part_3"):
        records.append(rec("u1", f"g{i}", part, 5.5 + (i % 4) * 0.5, when + timedelta(minutes=5 * int(part[-1]))))
for i in range(2):
    when = now - timedelta(days=5 - i)
    for part in ("part_1", "part_2", "part_3"):
        records.append(rec("u1", f"w{i}", part, 6.0, when + timedelta(minutes=5 * int(part[-1])), track="workplace"))

h = reports.history(records, focus="interview")
g, w = h["tracks"].get("general"), h["tracks"].get("workplace")
check("history: both tracks", g and w)
check("history: every general session from day 1 (no cut-off at 10)", g["sessions"] == 16 and len(g["history"]) == 16,
      g["sessions"])
check("history: day numbers start at 1 and keep counting", g["history"][0]["day"] == 1 and
      g["history"][-1]["day"] > g["history"][1]["day"], [r["day"] for r in g["history"][:3]])
check("history: the interview goal opens the workplace track first", h["default_track"] == "workplace")
check("history: rows hold scores only, no answers", "transcript" not in str(g["history"]))
check("window: the session older than two years has no detailed report",
      g["history"][0]["detail_available"] is False and g["history"][1]["detail_available"] is True)
check("history: improvement index over the whole general history", g["improvement_index"] is not None)
check("workplace only: a learner with only workplace sessions has a full block",
      reports.history([r for r in records if r.audit["track"] == "workplace"])["tracks"].get("workplace", {})
      .get("sessions") == 2)

rep = reports.session_report(records, "g14")
check("session report: three parts in order with answer, corrections and model answer",
      [p["part"] for p in rep["parts"]] == ["part_1", "part_2", "part_3"]
      and rep["parts"][0]["coaching"]["model_answer"] and rep["parts"][0]["transcript"])
check("session report: level per part and target level", rep["parts"][0]["level"] and rep["target_level"] == "B2")
old_rep = reports.session_report(records, "s-old")
check("session report: an old session keeps scores but no answers",
      old_rep and "transcript" not in old_rep["parts"][0] and old_rep["parts"][0]["score"] is not None)
check("session report: another learner's session is not found", reports.session_report(records, "nope") is None)
wrep = reports.session_report(records, "w1")
check("session report: workplace parts carry their scales", wrep["track"] == "workplace"
      and wrep["parts"][0]["competencies"] == ["interview"])

details = reports.reports_for_pdf(records, "general", g)
check(f"full report: at most {reports.PDF_MAX_SESSIONS} detailed sessions, newest first, all in the window",
      len(details) == reports.PDF_MAX_SESSIONS and details[0]["session_id"] == "g14"
      and all(d["detail_available"] for d in details), len(details))
badges, _ = an.achievements(an.sessions_of(records), records,
                            level_sessions=an.sessions_of([r for r in records if r.audit["track"] == "general"]))
check("milestones: practice over both tracks", any(b["id"] == "five_sessions" and b["earned"] for b in badges))

try:
    from app.services import report_pdf
    one = report_pdf.session_pdf(rep, "Test Learner")
    full = report_pdf.full_pdf("Test Learner", g, details, other=w)
    scores_only = report_pdf.full_pdf("T. L.", g, [], include_details=False)
    check("PDF: session report builds", one[:5] == b"%PDF-" and len(one) > 3000, len(one))
    check("PDF: full report builds with charts and details", full[:5] == b"%PDF-" and len(full) > len(one), len(full))
    check("PDF: scores-only report builds", scores_only[:5] == b"%PDF-", len(scores_only))
    if a.pdf_dir:
        os.makedirs(a.pdf_dir, exist_ok=True)
        for name, data in (("session.pdf", one), ("full.pdf", full), ("scores_only.pdf", scores_only)):
            with open(os.path.join(a.pdf_dir, name), "wb") as f:
                f.write(data)
        print("written to", a.pdf_dir)
except ImportError as e:
    check("PDF: reportlab installed", False, e)

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
