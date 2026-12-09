"""Recruiter study: does the workplace profile help recruiters decide better than a general band alone?

Design (within-subjects, counterbalanced): each recruiter rates the same consenting candidates twice, once from
the general band only (condition A) and once from the band plus the workplace profile: workplace level, per-scale
CEFR workplace levels and delivery (condition B), in a random order per recruiter, then listens to the candidate's
screening answers and gives a reference decision. Decisions: shortlist yes / no for a named role at a required level.

  prepare   builds the study packet from the learning database for candidates who agreed to take part
            (a CSV with user_id, one per line); candidates are pseudonymised (C01, C02, ...).
            Writes packet_A.csv, packet_B.csv (what each condition shows), key.csv (pseudonym -> user id, keep
            private) and responses_template.csv.
  score     reads the filled responses (recruiter, candidate, condition, shortlist, confidence_1to5, seconds,
            reference_shortlist) and reports per condition: agreement with the reference decision (percent and
            Cohen's kappa), mean confidence, mean time; and the paired comparison of correct decisions (exact
            McNemar test).

usage (from "Linguify new"):
  linguify-learning-svc-main\\.venv\\Scripts\\python.exe tools\\research\\recruiter_study.py prepare
      --consented consented.csv --role "Customer Service Representative" --level B2 --out study\\
  linguify-learning-svc-main\\.venv\\Scripts\\python.exe tools\\research\\recruiter_study.py score --responses responses.csv
"""
import argparse
import csv
import os
import random
import sys
from collections import defaultdict
from math import comb

HERE = os.path.dirname(os.path.abspath(__file__))


def kappa(pairs):
    n = len(pairs)
    if not n:
        return None
    po = sum(a == b for a, b in pairs) / n
    pa = sum(a for a, _ in pairs) / n
    pb = sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else None


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p for the discordant pairs b (A right, B wrong) and c (A wrong, B right)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def yes(v):
    return str(v).strip().lower() in ("1", "yes", "y", "true")


def prepare(a):
    svc = os.path.abspath(os.path.join(HERE, "..", "..", "linguify-learning-svc-main"))
    sys.path.insert(0, svc)
    os.chdir(svc)
    from app import create_app
    from app.models import Progress
    from app.services import workplace as wpl
    ids = [r[0].strip() for r in csv.reader(open(a.consented, encoding="utf-8-sig")) if r and r[0].strip()
           and r[0].strip().lower() != "user_id"]
    app = create_app()
    rows_a, rows_b, key = [], [], []
    with app.app_context():
        for i, uid in enumerate(ids, 1):
            prof = wpl.workplace_profile(Progress.query.filter_by(user_id=uid).all())
            if not prof["general"]:
                print(f"skipped {uid}: no general assessment")
                continue
            pid = f"C{i:02d}"
            key.append({"candidate": pid, "user_id": uid})
            g = prof["general"]
            base = {"candidate": pid, "role": a.role, "required_level": a.level, "pathway": g["pathway"],
                    "general_level": g["level"], "general_score": g["score"]}
            rows_a.append(base)
            wp = prof["workplace"] or {}
            rows_b.append({**base, "workplace_level": wp.get("level", "not assessed"),
                           "scales": "; ".join(f"{c['key']} {c['level']}" for c in prof["competencies"]),
                           "delivery": "; ".join(f"{d['name']} {d['status']}" for d in prof["delivery"])})
    os.makedirs(a.out, exist_ok=True)
    for name, rows in (("packet_A.csv", rows_a), ("packet_B.csv", rows_b), ("key.csv", key)):
        if rows:
            with open(os.path.join(a.out, name), "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
    rng = random.Random(a.seed)
    with open(os.path.join(a.out, "responses_template.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["recruiter", "order", "candidate", "condition", "shortlist", "confidence_1to5", "seconds",
                    "reference_shortlist"])
        for r in range(1, a.recruiters + 1):
            first = rng.choice("AB")  # counterbalanced order of the conditions
            for cond in (first, "B" if first == "A" else "A"):
                cands = [k["candidate"] for k in key]
                rng.shuffle(cands)
                for c in cands:
                    w.writerow([f"R{r:02d}", f"{first}{'B' if first == 'A' else 'A'}", c, cond, "", "", "", ""])
    print(f"{len(key)} candidates; packets in {a.out} (key.csv links pseudonyms to accounts: keep it private)")


def score(a):
    rows = list(csv.DictReader(open(a.responses, encoding="utf-8-sig")))
    rows = [r for r in rows if r.get("shortlist", "").strip() and r.get("reference_shortlist", "").strip()]
    by_cond = defaultdict(list)
    for r in rows:
        by_cond[r["condition"]].append(r)
    print(f"{len(rows)} decisions from {len({r['recruiter'] for r in rows})} recruiters\n")
    for cond in sorted(by_cond):
        rs = by_cond[cond]
        pairs = [(yes(r["shortlist"]), yes(r["reference_shortlist"])) for r in rs]
        agree = sum(x == y for x, y in pairs)
        conf = [float(r["confidence_1to5"]) for r in rs if r.get("confidence_1to5")]
        secs = [float(r["seconds"]) for r in rs if r.get("seconds")]
        k = kappa(pairs)
        print(f"== condition {cond} ({'general band only' if cond == 'A' else 'band + workplace profile'}): n={len(rs)}")
        print(f"   agreement with the reference decision {agree / len(rs):.0%}" + (f", Cohen's kappa {k:.2f}" if k is not None else ""))
        if conf:
            print(f"   mean confidence {sum(conf) / len(conf):.2f} / 5")
        if secs:
            print(f"   mean time {sum(secs) / len(secs):.0f} s per candidate")
    paired = defaultdict(dict)
    for r in rows:
        paired[(r["recruiter"], r["candidate"])][r["condition"]] = yes(r["shortlist"]) == yes(r["reference_shortlist"])
    both = [v for v in paired.values() if "A" in v and "B" in v]
    b = sum(v["A"] and not v["B"] for v in both)
    c = sum(v["B"] and not v["A"] for v in both)
    print(f"\n== paired: {len(both)} recruiter-candidate pairs; only A right {b}, only B right {c}; "
          f"exact McNemar p = {mcnemar_exact(b, c):.3f}")


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
p = sub.add_parser("prepare")
p.add_argument("--consented", required=True)
p.add_argument("--role", required=True)
p.add_argument("--level", default="B2")
p.add_argument("--recruiters", type=int, default=8)
p.add_argument("--seed", type=int, default=7)
p.add_argument("--out", default="recruiter_study")
s = sub.add_parser("score")
s.add_argument("--responses", required=True)
args = ap.parse_args()
prepare(args) if args.cmd == "prepare" else score(args)
