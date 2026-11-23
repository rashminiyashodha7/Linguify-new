"""Question-generation evidence from the stored sessions (thesis 3.6.1): how often generated tasks pass the Stage A
gates, which gates fail, how many attempts are needed and how often the bank fallback is used.

usage: linguify-orchestrator-svc-main\\.venv\\Scripts\\python.exe tools\\research\\gate_report.py
"""
import os
from collections import Counter, defaultdict

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-orchestrator-svc-main",
                         ".env"))
db = MongoClient(os.getenv("MONGO_URI")).get_default_database()
GATES = ("safety", "level_declared", "format_fit", "clarity", "construct_fit", "duplicate_control")

# sessions from before the gates (tasks stored as plain text) carry no gate results and are left out
tasks = [t for s in db.sessions.find({}, {"tasks": 1}) for t in s.get("tasks", []) if isinstance(t, dict)
         and "gates" in t]
by_part = defaultdict(list)
for t in tasks:
    by_part[t.get("part")].append(t)

print(f"{len(tasks)} tasks in {db.sessions.count_documents({})} sessions\n")
for part in sorted(by_part):
    items = by_part[part]
    attempts = [a for t in items for a in t.get("gates", [])]
    checked = [a for a in attempts if "error" not in a]
    fails = Counter(g for a in checked for g in GATES if a.get(g) is False)
    fallback = sum(t.get("source") == "bank_fallback" for t in items)
    first_pass = sum(1 for t in items if t.get("gates") and "error" not in t["gates"][0]
                     and all(t["gates"][0].get(g, True) for g in GATES))
    sims = [a.get("max_bank_similarity", 0) for a in checked]
    print(f"{part}: {len(items)} tasks, {len(attempts)} generation attempts "
          f"({sum('error' in a for a in attempts)} unparseable)")
    print(f"   passed at the first attempt: {first_pass / max(1, len(items)):.0%};  "
          f"bank fallback used: {fallback / max(1, len(items)):.0%}")
    print(f"   gate failures per checked attempt: " +
          (", ".join(f"{g} {n / len(checked):.0%}" for g, n in fails.most_common()) or "none"))
    if sims:
        print(f"   similarity to the banks: mean {sum(sims) / len(sims):.2f}, max {max(sims):.2f}, "
              f"flagged for review {sum(a.get('needs_review', False) for a in checked)}")
