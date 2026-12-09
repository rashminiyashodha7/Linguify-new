"""Question-generation evidence (thesis 3.6.1, Experiment E1): how often generated tasks pass the Stage A gates,
which gates fail, how Stage B scores them, how many attempts are needed and how often the bank fallback is used.

Reads the question_items collection (every generation attempt and every fallback item, with its gate results
and Stage B score). Sessions created before question_items existed are summarised from their gate logs.

usage: linguify-orchestrator-svc-main\\.venv\\Scripts\\python.exe tools\\research\\gate_report.py [--since 2026-11-26]
"""
import argparse
import os
import statistics
from collections import Counter, defaultdict
from datetime import datetime

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-orchestrator-svc-main",
                         ".env"))
GATES = ("safety", "level_declared", "format_fit", "clarity", "construct_fit", "scorability", "duplicate_control")
ap = argparse.ArgumentParser()
ap.add_argument("--since", help="only items created on or after this date (YYYY-MM-DD)")
ap.add_argument("--source", choices=["generated", "bank_fallback", "placement_bank"], help="only one kind of item")
args = ap.parse_args()
db = MongoClient(os.getenv("MONGO_URI")).get_default_database()

query = {}
if args.since:
    query["created_at"] = {"$gte": datetime.fromisoformat(args.since)}
if args.source:
    query["source"] = args.source
items = list(db.question_items.find(query, {"task": 0}))
print(f"{len(items)} question items" + (f" since {args.since}" if args.since else "") + "\n")

by_part = defaultdict(list)
for it in items:
    by_part[it["part"]].append(it)
for part in sorted(by_part):
    rows = by_part[part]
    gen = [r for r in rows if r["source"] == "generated"]
    fb = [r for r in rows if r["source"] == "bank_fallback"]
    print(f"== {part}: {len(gen)} generation attempts, {len(fb)} bank fallbacks")
    if gen:
        passed = [r for r in gen if all(r["gates"].get(g) for g in GATES)]
        fails = Counter(g for r in gen for g in GATES if r["gates"].get(g) is False)
        decisions = Counter(r["stage_b"]["decision"] for r in gen)
        critical = Counter(c for r in gen for c in r["stage_b"]["critical"])
        scores = [r["stage_b"]["final_score"] for r in gen]
        below = Counter(k for r in gen for k, ok in r["stage_b"]["passed"].items() if not ok)
        sims = [r["gates"].get("max_bank_similarity", 0) for r in gen]
        print(f"   all Stage A gates passed: {len(passed)}/{len(gen)} ({len(passed) / len(gen):.0%}); "
              f"accepted (gates + Stage B promote): {sum(r['accepted'] for r in gen)}/{len(gen)}")
        print("   gate failures: " + (", ".join(f"{g} {n}" for g, n in fails.most_common()) or "none"))
        print(f"   Stage B: {dict(decisions)}; critical {dict(critical) or 'none'}; score median "
              f"{statistics.median(scores):.1f} (min {min(scores):.1f}, max {max(scores):.1f})")
        print("   criteria below threshold: " + (", ".join(f"{k} {n}" for k, n in below.most_common()) or "none"))
        print(f"   similarity to the bank ({gen[0]['gates'].get('similarity_backend', '?')}): mean "
              f"{statistics.mean(sims):.2f}, max {max(sims):.2f}, marked for review "
              f"{sum(bool(r['gates'].get('needs_review')) for r in gen)}")
        rec = sum(1 for r in gen if r["stage_b"]["recognition"]["predicted"] == part)
        print(f"   recognised as {part} (Eq. 3.5): {rec}/{len(gen)}")
    print()

# per-task view from the sessions: attempts needed and fallback rate
tasks = [t for s in db.sessions.find({}, {"tasks": 1}) for t in s.get("tasks", []) if isinstance(t, dict)
         and "gates" in t]
if tasks:
    fallback = sum(t.get("source") == "bank_fallback" for t in tasks)
    attempts = [len([a for a in t["gates"] if isinstance(a, dict) and a.get("attempt") not in ("bank", "placement")]) for t in tasks]
    print(f"Sessions: {len(tasks)} tasks served; bank fallback {fallback} ({fallback / len(tasks):.0%}); "
          f"mean generation attempts per task {statistics.mean(attempts):.2f}")
