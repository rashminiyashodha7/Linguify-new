"""Checks of the learner-audience rules and the workplace bank, with no API call.

Proves that:
  - the audience rules keep adult-life and "school is over" questions away from secondary learners and keep
    presumptions about family away from everyone, while ordinary questions pass;
  - placement, fallback and exemplar questions given to a secondary learner all suit that audience;
  - every workplace bank item passes the Stage A gates that apply to bank items (safety, format, clarity,
    construct fit, scorability, audience fit) and names valid CEFR workplace scales;
  - workplace fallback tasks are well formed at every level, and their tasks carry the competencies;
  - the lexical difficulty of the workplace Part 1 questions rises with their intended level (reported).

usage (from "Linguify new"):
  linguify-orchestrator-svc-main\\.venv\\Scripts\\python.exe tools\\research\\test_audience_workplace.py
"""
import os
import statistics
import sys

os.environ.setdefault("SIMILARITY_BACKEND", "lexical")  # fast; the gates are the same rules
HERE = os.path.dirname(os.path.abspath(__file__))
SVC = os.path.abspath(os.path.join(HERE, "..", "..", "linguify-orchestrator-svc-main"))
sys.path.insert(0, SVC)
os.chdir(SVC)
from app.services import audience as aud, question_gates as qg  # noqa: E402
from app.services.gemini_service import GeminiService, LEVELS  # noqa: E402

RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))


# --- rules
check("secondary: work and money questions are refused", not aud.suits("What do you like about your job?", "secondary"))
check("secondary: 'school is over' questions are refused",
      not aud.suits("Do you miss your life at school?", "secondary")
      and not aud.suits("Who was your favourite teacher at school?", "secondary"))
check("secondary: everyday questions pass",
      aud.suits("What do you usually do at the weekend?", "secondary")
      and aud.suits("Which subject do you enjoy most at school?", "secondary")
      and aud.suits("What job would you like to do in the future?", "secondary"))
check("any audience: family presumptions are refused",
      all(not aud.suits("How do your children spend their free time?", a) for a in aud.AUDIENCES))
check("tertiary and workplace: work questions pass",
      aud.suits("What do you like about your job?", "tertiary") and aud.suits("What do you like about your job?", "workplace"))
check("unknown audience: no rule applies (older sessions keep working)", aud.suits("What is your salary?", None))
check("workplace track only for university students and professionals",
      aud.workplace_allowed("University Student") and aud.workplace_allowed("Working Professional")
      and not aud.workplace_allowed("School Student"))

# --- secondary learners get suitable bank questions
svc = GeminiService()
staircase = ["A2", "B1", "B2", "C1"]
bad = []
for _ in range(60):
    t = svc.placement_task(staircase, audience="secondary")
    bad += [q for q in t["questions"] if not aud.suits(q, "secondary")]
check("placement (60 draws): every question suits a secondary learner", not bad, bad[:3])
bad = []
for _ in range(40):
    for part in ("part_1", "part_2", "part_3"):
        t = svc.bank_fallback(part, "B1", "Describe a place you like to visit" if part == "part_3" else None,
                              audience="secondary")
        bad += [x for x in qg.task_texts(part, t) if not aud.suits(x, "secondary")]
check("fallback (40 draws x 3 parts): every task suits a secondary learner", not bad, bad[:3])
bad = [e for _ in range(20) for e in svc.exemplars("part_1", "B1", audience="secondary") if not aud.suits(e, "secondary")]
check("prompt exemplars for a secondary learner suit the audience", not bad, bad[:3])

# --- workplace bank through the gates
bank = aud.WORKPLACE_BANK
fails = []
for topic in bank["part_1"]:
    for i in range(0, len(topic["questions"]) - 3):
        qs = sorted(topic["questions"], key=lambda q: LEVELS.index(q["level"]))[i:i + 4]
        task = {"topic": topic["topic"], "questions": [q["q"] for q in qs], "target_level": qs[1]["level"]}
        ok, g = qg.check("part_1", "IELTS", task, audience="workplace", track="workplace")
        failed = [k for k in qg.GATE_NAMES + qg.EXTRA_GATES if g.get(k) is False and k != "duplicate_control"]
        if failed:
            fails.append((topic["topic"], failed))
for card in bank["part_2"]:
    task = {"topic": card["cue"], "cue_card": card["cue"], "bullets": card["bullets"], "closing": card["closing"],
            "target_level": "B1"}
    ok, g = qg.check("part_2", "IELTS", task, audience="workplace", track="workplace")
    failed = [k for k in qg.GATE_NAMES + qg.EXTRA_GATES if g.get(k) is False and k != "duplicate_control"]
    if failed:
        fails.append((card["cue"], failed))
p3 = bank["part_3"]
for i in range(0, len(p3), 4):
    qs = p3[i:i + 4]
    task = {"topic": qs[0]["theme"], "questions": [q["q"] for q in qs], "target_level": "B2"}
    ok, g = qg.check("part_3", "IELTS", task, audience="workplace", track="workplace")
    failed = [k for k in qg.GATE_NAMES + qg.EXTRA_GATES if g.get(k) is False and k != "duplicate_control"]
    if failed:
        fails.append((qs[0]["theme"], failed))
check("every workplace bank item passes the Stage A gates (bank items are their own duplicates)", not fails, fails[:4])
names = set(aud.COMPETENCIES)
check("every workplace item names valid CEFR workplace scales",
      all(set(c["competencies"]) <= names for c in bank["part_2"]) and all(set(q["competencies"]) <= names for q in p3))
check("all six CEFR workplace scales have bank items",
      names == {c for c in aud.PART_COMPETENCIES["part_1"]} | {c for x in bank["part_2"] for c in x["competencies"]}
      | {c for q in p3 for c in q["competencies"]})
check("every workplace Part 1 topic has questions from A2 to C1",
      all({q["level"] for q in t["questions"]} >= set(staircase) for t in bank["part_1"]))
check("workplace bank suits tertiary learners too (university students)",
      all(aud.suits(q["q"], "tertiary") for t in bank["part_1"] for q in t["questions"]) and
      all(aud.suits(q["q"], "tertiary") for q in p3))

# --- workplace fallback tasks
bad = []
for lv in LEVELS:
    for part in ("part_1", "part_2", "part_3"):
        t = svc._finish(part, svc.workplace_fallback(part, lv, "Describe a project you worked on in a team"))
        svc._label(part, t, "workplace", "workplace")
        if part != "part_2" and len(t["questions"]) != 4:
            bad.append((lv, part, "questions"))
        if not t.get("competencies") or not set(t["competencies"]) <= names:
            bad.append((lv, part, "competencies"))
        if part == "part_1" and "interview" not in t["competencies"]:
            bad.append((lv, part, "interview"))
check("workplace fallback: four questions or a cue card, with valid competencies, at every level", not bad, bad[:4])
t = {"questions": ["a?"], "competencies": ["meetings", "made_up"]}
check("competencies: invalid names dropped; Part 1 always 'interview', Part 2 always 'experience'",
      aud.competencies_for("part_3", t) == ["meetings"] and aud.competencies_for("part_1", {})[0] == "interview"
      and aud.competencies_for("part_2", {"competencies": ["cooperation"]}) == ["experience", "cooperation"])

# --- reported: lexical difficulty by intended level (calibrated on the research bank)
by_level = {}
for topic in bank["part_1"]:
    for q in topic["questions"]:
        by_level.setdefault(q["level"], []).append(LEVELS.index(qg.QUALITY.estimated_level([q["q"]])))
means = {lv: round(statistics.mean(v), 2) for lv, v in sorted(by_level.items(), key=lambda kv: LEVELS.index(kv[0]))}
order = list(means.values())
check("workplace Part 1: estimated difficulty rises with the intended level (A2 < C1)", order[0] < order[-1], means)

w = max(len(n) for n, _, _ in RESULTS)
for name, ok, detail in RESULTS:
    print(f"{'PASS' if ok else 'FAIL'}  {name:<{w}}  {detail if not ok else ''}")
print("\nreported: mean estimated level index of workplace Part 1 questions by intended level:", means)
failed = [n for n, ok, _ in RESULTS if not ok]
print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)} audience and workplace checks passed ({bank['version']})")
sys.exit(1 if failed else 0)
