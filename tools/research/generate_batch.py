"""Experiment E1 with the quality gates switched on (thesis Sections 3.6.1 and 8.4.2).

Generates tasks through the production generator (master prompt, Stage A gates, Stage B score, bank fallback)
for every part, pathway and target level asked for, without any learner account. Every attempt is stored in
question_items, so tools/research/gate_report.py summarises the run and question_review.py exports it for the
expert review that tests H1a.

usage (from "Linguify new"):
  linguify-orchestrator-svc-main\\.venv\\Scripts\\python.exe tools\\research\\generate_batch.py [--per-cell 2]
      [--levels B1,B2] [--pathways IELTS,CEFR]
Cost: up to 3 Gemini calls per task (one per attempt).
"""
import argparse
import json
import os
os.environ.setdefault("LLM_USAGE_TAG", "research")  # keep research calls out of the production cost report
import sys
from collections import Counter
from datetime import datetime

ORCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-orchestrator-svc-main")
sys.path.insert(0, os.path.abspath(ORCH))
os.chdir(os.path.abspath(ORCH))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ORCH, ".env"))
ap = argparse.ArgumentParser()
ap.add_argument("--per-cell", type=int, default=2, help="tasks per part x pathway x level")
ap.add_argument("--levels", default="B1,B2")
ap.add_argument("--pathways", default="IELTS,CEFR")
args = ap.parse_args()

from app.services.gemini_service import GeminiService  # noqa: E402
from app.services import question_gates  # noqa: E402

question_gates.SIMILARITY.wait(600)
svc = GeminiService()
start = datetime.utcnow()
summary = Counter()
for pathway in args.pathways.split(","):
    for level in args.levels.split(","):
        for part in ("part_1", "part_2", "part_3"):
            for _ in range(args.per_cell):
                previous = "A place you would like to visit" if part == "part_3" else None
                task, log, source = svc.generate_novel_task(part, pathway, previous_topic=previous, level=level)
                tries = [a for a in log if a.get("attempt") != "bank"]
                summary[(part, source)] += 1
                print(f"{pathway} {level} {part}: {source} after {len(tries)} attempt(s); "
                      f"Stage B {[a.get('stage_b', {}).get('decision') for a in tries]}; topic: {task.get('topic')}",
                      flush=True)
print("\nserved:", json.dumps({f"{p}/{s}": n for (p, s), n in sorted(summary.items())}))
print(f"run started {start:%Y-%m-%d %H:%M} UTC; summarise with:\n  gate_report.py --since {start:%Y-%m-%d}")
