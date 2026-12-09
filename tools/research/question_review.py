"""Expert review of generated questions, to test hypothesis H1a (thesis 1.7.1.1, 3.7.2.3): do the automatic
promote/reject decisions agree with expert reviewers in at least 80% of cases?

1. export  writes a blind review sheet (CSV): a sample of generated tasks with their wording, part and target
           level, and empty columns for each reviewer. The system's decisions are NOT in the sheet; they go to a
           separate key file, so reviewers judge without seeing them.
2. Reviewers fill, for every row, reviewerN_decision = promote / reject, using the rubric's reviewer form.
3. score   joins the sheet with the key and reports % agreement, Cohen's kappa, precision and recall
           (promote = positive), per reviewer and against the reviewers' consensus.

usage (from "Linguify new"):
  linguify-orchestrator-svc-main\\.venv\\Scripts\\python.exe tools\\research\\question_review.py export
      review_sheet.csv [--n 30] [--since 2026-11-26]
  python tools\\research\\question_review.py score review_sheet.csv
"""
import argparse
import csv
import json
import os
import random

ap = argparse.ArgumentParser()
ap.add_argument("action", choices=["export", "score"])
ap.add_argument("sheet")
ap.add_argument("--n", type=int, default=30)
ap.add_argument("--since")
ap.add_argument("--reviewers", type=int, default=2)
ap.add_argument("--seed", type=int, default=11)
args = ap.parse_args()
key_path = os.path.splitext(args.sheet)[0] + "_key.json"


def wording(part, task):
    if part == "part_2":
        lines = [task.get("cue_card", "")] + [f"- {b}" for b in task.get("bullets", [])] + [task.get("closing", "")]
    else:
        lines = [f"{i}. {q}" for i, q in enumerate(task.get("questions", []), 1)]
    return "\n".join(x for x in lines if x)


if args.action == "export":
    from datetime import datetime
    from dotenv import load_dotenv
    from pymongo import MongoClient
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                             "linguify-orchestrator-svc-main", ".env"))
    db = MongoClient(os.getenv("MONGO_URI")).get_default_database()
    query = {"source": "generated"}
    if args.since:
        query["created_at"] = {"$gte": datetime.fromisoformat(args.since)}
    items = list(db.question_items.find(query))
    if not items:
        raise SystemExit("No generated question items yet. Run generate_batch.py or some assessments first.")
    random.seed(args.seed)
    # a balanced sample: as many system-rejected as system-promoted items where possible
    acc = [i for i in items if i["accepted"]]
    rej = [i for i in items if not i["accepted"]]
    half = args.n // 2
    sample = random.sample(acc, min(half, len(acc))) + random.sample(rej, min(args.n - min(half, len(acc)), len(rej)))
    random.shuffle(sample)
    key = {}
    with open(args.sheet, "w", newline="", encoding="utf-8-sig") as f:
        cols = ["item", "part", "pathway", "target_level", "wording"] + \
               [f"reviewer{r}_decision" for r in range(1, args.reviewers + 1)] + \
               [f"reviewer{r}_note" for r in range(1, args.reviewers + 1)]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for n, it in enumerate(sample, 1):
            ref = f"Q{n:03d}"
            key[ref] = {"item_id": it["item_id"], "system": "promote" if it["accepted"] else "reject",
                        "stage_b": it["stage_b"]["final_score"], "gates_passed": all(
                            it["gates"].get(g) for g in ("safety", "level_declared", "format_fit", "clarity",
                                                         "construct_fit", "scorability", "duplicate_control"))}
            w.writerow({"item": ref, "part": it["part"], "pathway": it["pathway"],
                        "target_level": it["target_level"], "wording": wording(it["part"], it["task"])})
    json.dump(key, open(key_path, "w", encoding="utf-8"), indent=1)
    print(f"{len(sample)} items -> {args.sheet} (blind); key -> {key_path}")
    raise SystemExit(0)

# --- score ------------------------------------------------------------------------------------------------
key = json.load(open(key_path, encoding="utf-8"))
rows = list(csv.DictReader(open(args.sheet, encoding="utf-8-sig")))
reviewers = [c for c in rows[0] if c.endswith("_decision")]


def norm(v):
    v = (v or "").strip().lower()
    return "promote" if v.startswith("p") or v in ("accept", "yes", "1") else "reject" if v else None


def stats(pairs, label):
    pairs = [(s, e) for s, e in pairs if e]
    if not pairs:
        print(f"{label}: no decisions yet")
        return
    n = len(pairs)
    agree = sum(s == e for s, e in pairs) / n
    tp = sum(s == e == "promote" for s, e in pairs)
    fp = sum(s == "promote" and e == "reject" for s, e in pairs)
    fn = sum(s == "reject" and e == "promote" for s, e in pairs)
    ps = sum(s == "promote" for s, _ in pairs) / n
    pe = sum(e == "promote" for _, e in pairs) / n
    chance = ps * pe + (1 - ps) * (1 - pe)
    kappa = (agree - chance) / (1 - chance) if chance < 1 else float("nan")
    prec = tp / (tp + fp) if tp + fp else float("nan")
    rec = tp / (tp + fn) if tp + fn else float("nan")
    print(f"{label:<26} n={n:<4} agreement {agree:.0%}  kappa {kappa:.2f}  precision {prec:.2f}  recall {rec:.2f}"
          f"  {'H1a met (>= 80%)' if agree >= 0.8 else 'below the H1a criterion of 80%'}")


for r in reviewers:
    stats([(key[row["item"]]["system"], norm(row[r])) for row in rows], f"system vs {r.split('_')[0]}")
if len(reviewers) >= 2:
    stats([(norm(row[reviewers[0]]), norm(row[reviewers[1]])) for row in rows], "reviewer vs reviewer")
    consensus = []
    for row in rows:
        votes = [norm(row[r]) for r in reviewers if norm(row[r])]
        if votes and votes.count(votes[0]) == len(votes):
            consensus.append((key[row["item"]]["system"], votes[0]))
    stats(consensus, "system vs consensus")
