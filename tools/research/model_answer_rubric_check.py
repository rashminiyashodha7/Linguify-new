"""Back-test of the model-answer quality rubric (assessment-svc/app/services/model_answer_check.py) on the model
answers already stored with learners' answers. Read-only: it prints how many stored model answers would pass,
the mean of each criterion, the most common problems, and one line per answer (part, level, words, measures).

Use it to (1) show the rubric's pass rate on real output, (2) recalibrate LEVEL_BANDS when the generator changes,
and (3) pick answers for the teacher rating in correction_review.py (model_answer 1-5), to check that answers the
rubric passes are the ones teachers rate well.

usage (from "Linguify new"):
  linguify-learning-svc-main\\.venv\\Scripts\\python.exe tools\\research\\model_answer_rubric_check.py [--lines]
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "linguify-assessment-svc-main"))

from dotenv import load_dotenv  # noqa: E402
import sqlalchemy as sa  # noqa: E402

from app.services import model_answer_check as rubric  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--lines", action="store_true", help="print one line per answer")
args = ap.parse_args()

load_dotenv(os.path.join(ROOT, "linguify-learning-svc-main", ".env"))
engine = sa.create_engine(os.environ["DATABASE_URL"])
with engine.connect() as c:
    rows = c.execute(sa.text("SELECT part, question, coaching FROM user_progress WHERE coaching IS NOT NULL")).fetchall()

n = passed = 0
issues = collections.Counter()
criteria = collections.defaultdict(list)
lines = []
for part, question, coaching in rows:
    co = json.loads(coaching) if isinstance(coaching, str) else (coaching or {})
    answer = co.get("model_answer")
    if not answer or not question:
        continue
    r = rubric.check(answer, question, part, co.get("model_answer_level") or "B2")
    n += 1
    passed += r["passed"]
    for k, v in r["criteria"].items():
        criteria[k].append(v)
    for i in r["issues"]:
        issues[i.split(":")[0]] += 1
    lines.append(f"{part} {r['level']} words={r['words']} items={r['questions']} {r['measures']} "
                 f"passed={r['passed']} {r['issues'][:2]}")

print(f"rubric {rubric.RUBRIC_VERSION}: {n} stored model answers, {passed} pass ({passed / max(1, n):.0%})")
print("mean criterion scores:", {k: round(sum(v) / len(v), 3) for k, v in criteria.items()})
print("problems found:", issues.most_common())
if args.lines:
    print("\n".join(lines))
