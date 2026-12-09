"""Teacher validation of the coaching: are the red/green corrections right, what did they miss, and are the
model answers and vocabulary useful?

  export   writes two sheets from stored answers (no learner names; answers are numbered):
             corrections_sheet.csv  one row per correction shown to the learner. The reviewer writes a verdict:
                                    correct       a real error, and the correction is right
                                    wrong_fix     a real error, but the correction is wrong or unnatural
                                    not_an_error  the learner's words were acceptable
                                    unclear       cannot tell from the transcript (possibly misheard)
             answers_sheet.csv      one row per answer. The reviewer writes missed_errors (the number of
                                    errors the coaching did not mark), model_answer (1-5: 5 = a model answer a
                                    teacher would give at that level), vocabulary (0-5: useful items)
           plus a key file linking the numbers to the stored records (kept by the researcher).
  score    reads one or two reviewers' sheets and reports precision (correct / judged), precision by type,
           how corrections marked "possibly misheard" were judged, missed errors per 100 words and the
           estimated recall, model-answer and vocabulary ratings, and, with two reviewers, Cohen's kappa.

usage (from "Linguify new"):
  linguify-learning-svc-main\\.venv\\Scripts\\python.exe tools\\research\\correction_review.py export [--n 40]
  python tools\\research\\correction_review.py score corrections_sheet.csv answers_sheet.csv
         [--second corrections_r2.csv answers_r2.csv]
"""
import argparse
import csv
import json
import os
import sys
from collections import Counter, defaultdict

ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
ex = sub.add_parser("export")
ex.add_argument("--n", type=int, default=40, help="answers to export (newest first)")
ex.add_argument("--out", default=".")
sc = sub.add_parser("score")
sc.add_argument("corrections")
sc.add_argument("answers")
sc.add_argument("--second", nargs=2, metavar=("CORRECTIONS", "ANSWERS"))
a = ap.parse_args()
VERDICTS = ("correct", "wrong_fix", "not_an_error", "unclear")

if a.cmd == "export":
    SVC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-learning-svc-main")
    sys.path.insert(0, os.path.abspath(SVC))
    here = os.path.abspath(a.out)
    os.chdir(os.path.abspath(SVC))
    from app import create_app  # noqa: E402
    from app.models import Progress  # noqa: E402
    with create_app().app_context():
        rows = [r for r in Progress.query.order_by(Progress.timestamp.desc()).limit(2000).all()
                if isinstance(r.coaching, dict) and r.transcript][:a.n]
    key, crow, arow = {}, [], []
    for i, r in enumerate(rows, 1):
        aid = f"A{i:03d}"
        key[aid] = r.id
        c = r.coaching
        for j, k in enumerate(c.get("corrections", []), 1):
            crow.append({"row": f"{aid}-{j}", "answer": aid, "part": r.part, "type": k["type"],
                         "shown_as": "possibly misheard" if k.get("asr_uncertain") else "error",
                         "learner_said": k["original"], "correction": k["corrected"],
                         "explanation": k.get("explanation", ""), "verdict": "", "note": ""})
        arow.append({"answer": aid, "part": r.part, "pathway": r.pathway,
                     "level_aimed_at": (r.audit or {}).get("target_level"),
                     "question": r.question, "transcript": r.transcript,
                     "words": len((r.transcript or "").split()),
                     "corrections_shown": len(c.get("corrections", [])),
                     "model_answer": c.get("model_answer", ""), "model_answer_level": c.get("model_answer_level"),
                     "vocabulary": " | ".join(f"{v['item']}: {v['example']}" for v in c.get("vocabulary", [])),
                     "missed_errors": "", "model_answer_rating": "",
                     "vocabulary_rating": "", "note": ""})
    for name, data in (("corrections_sheet.csv", crow), ("answers_sheet.csv", arow)):
        with open(os.path.join(here, name), "w", newline="", encoding="utf-8-sig") as f:
            if data:
                w = csv.DictWriter(f, fieldnames=list(data[0].keys()))
                w.writeheader()
                w.writerows(data)
    json.dump(key, open(os.path.join(here, "correction_review_key.json"), "w"), indent=1)
    print(f"{len(arow)} answers, {len(crow)} corrections -> corrections_sheet.csv, answers_sheet.csv "
          f"(key: correction_review_key.json, keep it away from the reviewers)")
    print("Reviewers work independently; give each a copy of both sheets.")
    sys.exit(0)


def load(path):
    return list(csv.DictReader(open(path, encoding="utf-8-sig")))


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def report(cpath, apath, label):
    corr, ans = load(cpath), load(apath)
    judged = [r for r in corr if r["verdict"].strip().lower() in VERDICTS]
    v = Counter(r["verdict"].strip().lower() for r in judged)
    n = len(judged)
    print(f"== {label}: {n} of {len(corr)} corrections judged")
    if n:
        print(f"   precision (correct / judged): {v['correct'] / n:.0%}; real errors (correct + wrong_fix): "
              f"{(v['correct'] + v['wrong_fix']) / n:.0%}; not an error: {v['not_an_error'] / n:.0%}; "
              f"unclear: {v['unclear'] / n:.0%}")
        by_type = defaultdict(Counter)
        for r in judged:
            by_type[r["type"]][r["verdict"].strip().lower()] += 1
        for t, c in sorted(by_type.items(), key=lambda kv: -sum(kv[1].values())):
            m = sum(c.values())
            print(f"   {t:<14} n={m:<4} precision {c['correct'] / m:.0%}")
        mis = [r for r in judged if r["shown_as"] == "possibly misheard"]
        if mis:
            c = Counter(r["verdict"].strip().lower() for r in mis)
            print(f"   shown as 'possibly misheard' (n={len(mis)}): " + ", ".join(f"{k} {c[k]}" for k in VERDICTS))
    missed = [num(r["missed_errors"]) for r in ans if num(r["missed_errors"]) is not None]
    words = sum(num(r["words"]) or 0 for r in ans if num(r["missed_errors"]) is not None)
    if missed:
        found = v["correct"] + v["wrong_fix"]
        print(f"   missed errors: {sum(missed):g} in {len(missed)} answers ({sum(missed) / max(1, words) * 100:.1f} "
              f"per 100 words); estimated recall {found / max(1, found + sum(missed)):.0%}")
    for col, top in (("model_answer_rating", 5), ("vocabulary_rating", 5)):
        vals = [num(r[col]) for r in ans if num(r[col]) is not None]
        if vals:
            print(f"   {col}: mean {sum(vals) / len(vals):.2f} of {top} (n={len(vals)})")
    return {r["row"]: r["verdict"].strip().lower() for r in judged}


first = report(a.corrections, a.answers, "reviewer 1")
if a.second:
    second = report(a.second[0], a.second[1], "reviewer 2")
    both = [(first[k], second[k]) for k in first if k in second]
    if both:
        po = sum(x == y for x, y in both) / len(both)
        c1, c2 = Counter(x for x, _ in both), Counter(y for _, y in both)
        pe = sum(c1[k] * c2[k] for k in VERDICTS) / len(both) ** 2
        kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
        print(f"== agreement between reviewers on {len(both)} corrections: {po:.0%}, Cohen's kappa {kappa:.2f}")
