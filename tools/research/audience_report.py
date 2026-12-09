"""Evidence that the questions suit each learner category (secondary, tertiary, workplace) and each track.

Reads question_items (every generation attempt and every bank item served, with gates and Stage B) and reports,
per audience and track:
  - tasks served and where they came from (generated, bank fallback, placement bank, workplace bank);
  - the audience_fit gate: how often generated attempts break an audience rule, and which rules;
  - questions served that break a rule (should be 0: the gate and the bank filters stop them);
  - the estimated level of the questions (lexical difficulty, quality.py) against the target level;
  - for the workplace track, which CEFR workplace scales the served tasks give evidence for.
It also reports the bank coverage per audience (how many research-bank items each audience can be given).

usage (from "Linguify new"):
  linguify-orchestrator-svc-main\\.venv\\Scripts\\python.exe tools\\research\\audience_report.py [--since 2026-11-27]
      [--csv items.csv]   one row per served task, for a teacher rating of suitability (column suitable_1to5)
"""
import argparse
import csv
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime

os.environ.setdefault("SIMILARITY_BACKEND", "lexical")
HERE = os.path.dirname(os.path.abspath(__file__))
SVC = os.path.abspath(os.path.join(HERE, "..", "..", "linguify-orchestrator-svc-main"))
sys.path.insert(0, SVC)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(SVC, ".env"))
from pymongo import MongoClient  # noqa: E402
from app.services import audience as aud, question_gates as qg  # noqa: E402

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
ap = argparse.ArgumentParser()
ap.add_argument("--since")
ap.add_argument("--csv")
a = ap.parse_args()
db = MongoClient(os.getenv("MONGO_URI")).get_default_database()
query = {"created_at": {"$gte": datetime.fromisoformat(a.since)}} if a.since else {}
items = list(db.question_items.find(query))


def pct(x, n):
    return f"{x / n:.0%} ({x}/{n})" if n else "-"


def texts(it):
    return qg.task_texts(it["part"], it.get("task") or {})


print(f"{len(items)} question items{' since ' + a.since if a.since else ''}\n")
groups = defaultdict(list)
for it in items:
    groups[(it.get("audience") or "unknown (before categories)", it.get("track") or "general")].append(it)

rows = []
for (audience, track), its in sorted(groups.items()):
    served = [i for i in its if i.get("accepted")]
    gen = [i for i in its if i.get("source") == "generated"]
    print(f"== audience {audience}, track {track}: {len(served)} tasks served, {len(gen)} generation attempts")
    print("   sources served:", dict(Counter(i["source"] for i in served)))
    checked = [i for i in gen if "audience_fit" in (i.get("gates") or {})]
    if checked:
        bad = [i for i in checked if i["gates"].get("audience_fit") is False]
        rules = Counter(r for i in bad for p in i["gates"].get("audience_problems", []) for r in p.get("rules", []))
        print(f"   generated attempts failing audience_fit: {pct(len(bad), len(checked))}; rules: {dict(rules)}")
    if audience in aud.AUDIENCES:
        broken = [(i["part"], t) for i in served for t in texts(i) if not aud.suits(t, audience)]
        print(f"   served questions breaking an audience rule: {len(broken)}" + (f"  e.g. {broken[:2]}" if broken else ""))
    gaps = Counter()
    for i in served:
        est = qg.QUALITY.estimated_level([t for t in texts(i) if t.strip()])
        if est and i.get("target_level") in LEVELS:
            gaps[LEVELS.index(est) - LEVELS.index(i["target_level"])] += 1
    n = sum(gaps.values())
    if n:
        print(f"   estimated question level - target level: {dict(sorted(gaps.items()))}; within one level "
              f"{pct(sum(v for g, v in gaps.items() if abs(g) <= 1), n)}")
    if track == "workplace":
        comps = Counter(c for i in served for c in (i.get("task") or {}).get("competencies", []))
        print("   CEFR workplace scales covered:", dict(comps))
    for i in served:
        rows.append({"id": str(i["_id"]), "audience": audience, "track": track, "part": i["part"],
                     "source": i["source"], "target_level": i.get("target_level"),
                     "topic": (i.get("task") or {}).get("topic"), "questions": " | ".join(texts(i)),
                     "suitable_1to5": ""})
    print()

print("== research bank coverage per audience (items each audience can be given)")
bank = qg.BANKS
for audience in aud.AUDIENCES:
    p1 = sum(aud.suits(q["q"], audience) for t in bank["part_1"] for q in t["questions"])
    p2 = sum(aud.suits(c["cue"] + " " + " ".join(c["bullets"]) + " " + c.get("closing", ""), audience) for c in bank["part_2"])
    p3 = sum(aud.suits(q["q"], audience) for q in bank["part_3"])
    print(f"   {audience:<10} part 1 {p1}/{sum(len(t['questions']) for t in bank['part_1'])}, part 2 {p2}/{len(bank['part_2'])}, "
          f"part 3 {p3}/{len(bank['part_3'])}")
if a.csv:
    with open(a.csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["id"])
        w.writeheader()
        w.writerows(rows)
    print(f"\nwritten {a.csv}: ask teachers to rate suitability (1-5) for the stated audience")
