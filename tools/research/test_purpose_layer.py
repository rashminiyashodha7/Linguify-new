"""Checks of the purpose layer without services or API calls: tracks, goal progress, workplace profile and the
recruiter's per-competency match.

Proves that:
  - workplace answers never move the general level (the level model, recruiter summary and dashboard use general
    records only), and records from before the workplace track count as general;
  - the workplace profile gives each CEFR workplace scale the level of its own recent answers;
  - goal progress reports reached / on track / at risk / need more sessions from the target level's cut point
    and a least-squares pace, and never invents a pace from too few sessions;
  - the competency match is per scale (met / below / not assessed), never one number.

usage (from "Linguify new"):
  linguify-learning-svc-main\\.venv\\Scripts\\python.exe tools\\research\\test_purpose_layer.py
"""
import importlib.util
import os
import sys
from datetime import date, datetime, timedelta
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "linguify-learning-svc-main"))
from app.services import analytics_service as an, workplace as wpl  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "workplace_match", os.path.join(ROOT, "linguify-portal-svc-main", "app", "services", "workplace_match.py"))
wm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wm)

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))


T0 = datetime(2026, 9, 1, 10, 0)


def rec(session, part, score, day, track=None, comps=None, delivery=None, pathway="IELTS"):
    audit = {"track": track} if track else {}
    if comps:
        audit["competencies"] = comps
    return SimpleNamespace(id=f"{session}-{part}", session_id=session, part=part, score=score, reviewed_score=None,
                           effective_score=score, pathway=pathway, timestamp=T0 + timedelta(days=day, minutes=int(part[-1])),
                           criteria={"fluency_coherence": score, "lexical_resource": score, "grammar": score},
                           metrics={}, coaching={"delivery": delivery} if delivery else None, audit=audit or None,
                           weakness="", needs_review=False)


def session(sid, score, day, track=None, comps=None, delivery=None):
    return [rec(sid, p, score, day, track, (comps or {}).get(p), delivery) for p in ("part_1", "part_2", "part_3")]


general = session("g1", 5.0, 0) + session("g2", 5.5, 10) + session("g3", 6.0, 20)
work = session("w1", 4.0, 21, "workplace",
               {"part_1": ["interview"], "part_2": ["experience", "cooperation"], "part_3": ["meetings"]},
               [{"name": "confidence", "status": "developing"}, {"name": "accuracy", "status": "good"}])
work[0].effective_score = 6.5  # interview answer stronger than the rest
legacy = [SimpleNamespace(**{**vars(r), "audit": None}) for r in general]

# --- tracks
g, w = wpl.split(general + work)
check("workplace records are separated from general records", len(g) == 9 and len(w) == 3, (len(g), len(w)))
check("records without a track (before the workplace track) count as general", wpl.split(legacy)[1] == [])
s_all = an.learner_state(wpl.general_records(general + work))
s_gen = an.learner_state(general)
check("general level model unchanged by workplace answers",
      s_all["current_score"] == s_gen["current_score"] and s_all["working_level"] == s_gen["working_level"],
      (s_all["current_score"], s_gen["current_score"]))
check("a learner with only workplace answers still has records for the roadmap", len(wpl.general_records(work)) == 3)

# --- workplace profile
prof = wpl.workplace_profile(general + work)
comps = {c["key"]: c for c in prof["competencies"]}
check("profile has general and workplace levels", prof["general"]["level"] == "B2" and prof["workplace"]["level"] == "B1",
      (prof["general"]["level"], prof["workplace"]["level"]))
check("each competency gets the level of its own answers (interview 6.5 -> B2, meetings 4.0 -> B1)",
      comps["interview"]["level"] == "B2" and comps["meetings"]["level"] == "B1", {k: v["level"] for k, v in comps.items()})
check("a part can give evidence for two competencies", "experience" in comps and "cooperation" in comps)
check("divergence = workplace level - general level, in levels", prof["divergence"] == -1, prof["divergence"])
check("delivery summarised from the latest workplace session",
      {d["name"]: d["status"] for d in prof["delivery"]} == {"confidence": "developing", "accuracy": "good"})
check("no workplace evidence -> no workplace block", wpl.workplace_profile(general)["workplace"] is None)

# --- goal progress
sessions = an.sessions_of(general)
today = date(2026, 9, 25)
goal = {"goal": "Interview Preparation", "focus": "interview", "target_level": "C1",
        "target_date": (today + timedelta(days=70)).isoformat()}
gp = wpl.goal_progress(goal, s_gen, sessions, "IELTS", today)
check("pace from a least-squares line: +0.5 band per 10 days = 0.35 per week", abs(gp["pace_per_week"] - 0.35) < 0.01,
      gp.get("pace_per_week"))
check("C1 target (cut 7.0) from the current level -> on track in 10 weeks", gp["status"] == "on_track", gp)
gp = wpl.goal_progress({**goal, "target_date": (today + timedelta(days=14)).isoformat()}, s_gen, sessions, "IELTS", today)
check("same pace with two weeks left -> at risk", gp["status"] == "at_risk", gp["status"])
gp = wpl.goal_progress({**goal, "target_level": "B1"}, s_gen, sessions, "IELTS", today)
check("target already reached", gp["status"] == "reached", gp["status"])
gp = wpl.goal_progress(goal, an.learner_state(general[:6]), an.sessions_of(general[:6]), "IELTS", today)
check("two sessions are too few for a pace", gp["status"] == "need_more_sessions" and gp["pace_per_week"] is None, gp)
check("no target level -> no_target", wpl.goal_progress({"goal": "IELTS Exam"}, s_gen, sessions, "IELTS", today)["status"] == "no_target")
check("not assessed yet", wpl.goal_progress(goal, None, [], "IELTS", today)["status"] == "not_assessed")
gp = wpl.goal_progress({**goal, "target_date": (today - timedelta(days=1)).isoformat()}, s_gen, sessions, "IELTS", today)
check("date passed", gp["status"] == "date_passed", gp["status"])
check("goal context asks the roadmap for interview speaking",
      "interview" in wpl.goal_context(goal, {"status": "on_track"}).lower())

# --- competency match (portal)
m = wm.competency_match(prof, "B2", ["interview", "meetings", "information_exchange", "not_a_scale"])
rows = {r["key"]: r for r in m["rows"]}
check("unknown scale names are ignored", "not_a_scale" not in rows and m["total"] == 3)
check("interview at B2 for a B2 role: met", rows["interview"]["status"] == "met")
check("meetings at B1 for a B2 role: below by one level",
      rows["meetings"]["status"] == "below" and rows["meetings"]["gap"] == -1)
check("no evidence: not assessed (never counted as met)", rows["information_exchange"]["status"] == "not_assessed")
check("reported per scale, not as one number", m["met"] == 1 and m["assessed"] == 2 and not m["all_met"])
check("no scales named -> no match block", wm.competency_match(prof, "B2", []) is None)

w_ = max(len(n) for n, _, _ in RESULTS)
for name, ok, detail in RESULTS:
    print(f"{'PASS' if ok else 'FAIL'}  {name:<{w_}}  {detail if not ok else ''}")
failed = [n for n, ok, _ in RESULTS if not ok]
print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} purpose-layer checks passed")
sys.exit(1 if failed else 0)
