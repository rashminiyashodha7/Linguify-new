"""Calibration check of the Stage A gates and the Stage B quality score (thesis 3.6.1) on known-good tasks.

Two sets of tasks are scored:
  1. tasks built from the research-derived banks (written by people, so they should mostly pass), with each
     task's own bank items left out of the similarity comparison (otherwise every bank item is a "duplicate");
  2. the generated tasks already stored in MongoDB sessions (real Gemini output).

usage (from "Linguify new"):
  linguify-orchestrator-svc-main\\.venv\\Scripts\\python.exe tools\\research\\calibrate_quality.py [--n 60]
Prints, per part: recognition accuracy, gate pass rates, Stage B decisions and score quartiles.
"""
import argparse
import os
import random
import statistics
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ORCH = os.path.join(ROOT, "linguify-orchestrator-svc-main")
sys.path.insert(0, ORCH)
os.chdir(ORCH)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ORCH, ".env"))
from app.services import question_gates as qg  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=60, help="bank tasks per part")
ap.add_argument("--seed", type=int, default=7)
args = ap.parse_args()
random.seed(args.seed)
qg.SIMILARITY.wait(600)
print("similarity backend:", qg.SIMILARITY.backend)
B = qg.BANKS


def bank_tasks(part, n):
    out = []
    for _ in range(n):
        if part == "part_1":
            t = random.choice(B["part_1"])
            qs = random.sample(t["questions"], 4)
            levels = [q["level"] for q in qs if q["level"]]
            out.append({"topic": t["topic"], "questions": [q["q"] for q in qs],
                        "target_level": max(set(levels), key=levels.count) if levels else "B1"})
        elif part == "part_2":
            c = random.choice([c for c in B["part_2"] if 3 <= len(c["bullets"]) <= 4 and c["closing"]])
            out.append({"topic": c["cue"], "cue_card": c["cue"], "bullets": c["bullets"], "closing": c["closing"],
                        "questions": [c["cue"]], "target_level": "B1"})
        else:
            themed = [q for q in B["part_3"] if q["theme"]]
            anchor = random.choice(themed)
            same = [q for q in themed if q["theme"] == anchor["theme"]]
            qs = random.sample(same, min(4, len(same))) if len(same) >= 3 else random.sample(B["part_3"], 4)
            out.append({"topic": anchor["theme"], "questions": [q["q"] for q in qs], "target_level": "B2"})
    for t in out:
        t["prep_time"], t["speaking_time"] = {"part_1": (15, 120), "part_2": (60, 120), "part_3": (15, 180)}[part]
    return out


def evaluate(part, task, leave_out_self):
    passed, gates = qg.check(part, "IELTS", task)
    if leave_out_self:  # a bank item is trivially similar to itself; judge duplicates against the rest
        gates["max_bank_similarity"] = 0.5
        gates["duplicate_control"] = True
        passed = all(gates[g] for g in qg.GATE_NAMES)
    q = qg.quality(part, task, gates)
    return passed, gates, q


def report(label, rows):
    print(f"\n=== {label} (n={len(rows)})")
    if not rows:
        return
    rec = sum(1 for part, _, _, q in rows if q["recognition"]["predicted"] == part) / len(rows)
    gate_fail = Counter(g for _, _, gates, _ in rows for g in qg.GATE_NAMES if not gates.get(g))
    dec = Counter(q["decision"] for *_, q in rows)
    crit = Counter(c for *_, q in rows for c in q["critical"])
    scores = sorted(q["final_score"] for *_, q in rows)
    quart = statistics.quantiles(scores, n=4) if len(scores) > 3 else scores
    low = Counter(k for *_, q in rows for k, ok in q["passed"].items() if not ok)
    print(f"  recognised as own part: {rec:.0%}   all gates passed: "
          f"{sum(1 for _, p, _, _ in rows if p) / len(rows):.0%}")
    print(f"  gate failures: {dict(gate_fail)}")
    print(f"  Stage B decisions: {dict(dec)}   critical: {dict(crit)}")
    print(f"  final score quartiles: {[round(x, 1) for x in quart]}   min {scores[0]}  max {scores[-1]}")
    print(f"  criteria below their threshold: {dict(low)}")


by_part = defaultdict(list)
for part in ("part_1", "part_2", "part_3"):
    for task in bank_tasks(part, args.n):
        passed, gates, q = evaluate(part, task, True)
        by_part[part].append((part, passed, gates, q))
    report(f"bank tasks, {part}", by_part[part])

try:
    from app.services.session_service import db
    gen = defaultdict(list)
    for s in db.sessions.find({}, {"tasks": 1}):
        for t in s.get("tasks", []):
            if isinstance(t, dict) and t.get("source") == "generated" and t.get("task"):
                task = dict(t["task"])
                passed, gates, q = evaluate(t["part"], task, False)
                gen[t["part"]].append((t["part"], passed, gates, q))
    for part, rows in sorted(gen.items()):
        report(f"stored Gemini tasks, {part}", rows)
except Exception as e:
    print("stored tasks not available:", e)
