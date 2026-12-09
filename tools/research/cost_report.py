"""Measured language-model cost per assessment and plan margins (thesis Section 4.10.5, Tables 24-25).

Reads the token logs every service writes (<service>/usage/llm_usage.jsonl) and reports:
  - calls, mean tokens (prompt / output / thinking) and cost per call for each role;
  - calls per assessment, derived from the logs themselves: each scored answer makes one validation call,
    so (task_generator calls / validation calls) is the generation attempts per part, and so on;
  - the cost of one full three-part assessment and the contribution margin of every paid plan.

usage (from "Linguify new"):
  python tools\\research\\cost_report.py [--since 2026-11-20] [--usd-in 0.30] [--usd-out 2.50] [--lkr 336.66]
Prices: Gemini 2.5 Flash, USD per million tokens (thinking tokens are billed as output).
"""
import argparse
import glob
import json
import os
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ap = argparse.ArgumentParser()
ap.add_argument("--since", default="")
ap.add_argument("--usd-in", type=float, default=0.30)
ap.add_argument("--usd-out", type=float, default=2.50)
ap.add_argument("--lkr", type=float, default=336.66, help="LKR per USD (CBSL, 30 June 2026)")
ap.add_argument("--include-research", action="store_true", help="also count calls tagged by research scripts")
ap.add_argument("--design", action="store_true",
                help="calls per assessment from the pipeline design (--gen-attempts, --runs) instead of the log "
                     "ratios; use it when the log mixes research runs with real assessments")
ap.add_argument("--gen-attempts", type=float, default=1.17, help="generation attempts per part (gate_report.py)")
ap.add_argument("--runs", type=int, default=3, help="assessor runs per answer (ASSESSOR_RUNS)")
ap.add_argument("--retry-allowance", type=float, default=0.0,
                help="extra share for failed calls not in the log (the thesis used 0.30)")
args = ap.parse_args()

rows = []
for path in glob.glob(os.path.join(ROOT, "linguify-*", "usage", "llm_usage.jsonl")):
    for line in open(path, encoding="utf-8"):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("ts", "") >= args.since and r.get("role") != "smoke_test" and \
                (args.include_research or r.get("tag") != "research"):
            rows.append(r)
if not rows:
    raise SystemExit("No usage records yet. Run assessments (or the research scripts) first.")


def lkr(r):
    out = r.get("output_tokens", 0) + r.get("thinking_tokens", 0)
    return (r.get("prompt_tokens", 0) * args.usd_in + out * args.usd_out) / 1e6 * args.lkr


by_role = defaultdict(list)
for r in rows:
    by_role[r["role"]].append(r)

print(f"{len(rows)} calls since {args.since or 'the start'}; {sum(r.get('estimated', False) for r in rows)} "
      f"with estimated tokens\n")
print(f"{'role':<16}{'calls':>7}{'prompt':>9}{'output':>9}{'thinking':>10}{'LKR/call':>10}")
mean_cost = {}
for role, rs in sorted(by_role.items()):
    n = len(rs)
    mean = lambda k: sum(r.get(k, 0) for r in rs) / n  # noqa: E731
    mean_cost[role] = sum(lkr(r) for r in rs) / n
    print(f"{role:<16}{n:>7}{mean('prompt_tokens'):>9.0f}{mean('output_tokens'):>9.0f}"
          f"{mean('thinking_tokens'):>10.0f}{mean_cost[role]:>10.3f}")

answers = len(by_role.get("validation", [])) or len(by_role.get("syntax", []))
if args.design:
    per_part = {"task_generator": args.gen_attempts, "validation": 1, "syntax": 1, "assessor": args.runs,
                "coaching": 1}
    roadmaps = 1  # refreshed once per assessment (learning service)
    print("\nCalls per assessment from the pipeline design, priced with the measured cost per call")
else:
    if not answers:
        raise SystemExit("\nNo scored answers in the log, so calls per assessment cannot be derived (use --design).")
    per_part = {role: len(by_role.get(role, [])) / answers for role in ("task_generator", "validation", "syntax", "coaching",
                                                                         "assessor")}
    assessments = answers / 3
    roadmaps = len(by_role.get("roadmap", [])) / assessments if assessments else 0
cost = (3 * sum(per_part[r] * mean_cost.get(r, 0) for r in per_part) + roadmaps * mean_cost.get("roadmap", 0))
cost *= 1 + args.retry_allowance
calls = 3 * sum(per_part.values()) + roadmaps
print(f"\nPer scored answer: {per_part['task_generator']:.2f} generation attempts, {per_part['assessor']:.2f} "
      f"assessor runs; {roadmaps:.2f} roadmap calls per assessment")
print(f"One three-part assessment: about {calls:.1f} calls, LKR {cost:.2f}")

# Table 24 with the measured cost (price, payment fee, expected assessments a month as in the thesis)
plans = [("Learner Plus (monthly)", 990, 0.033, 8), ("Learner Plus (annual)", 825, 0.033, 8),
         ("IELTS Exam Pack (per pack)", 2490, 0.033, 15), ("Institution Licence (per learner)", 250, 0.0, 4),
         ("Free learner (cost)", 0, 0.0, 1)]
print(f"\n{'plan':<36}{'revenue':>9}{'fee':>7}{'AI cost':>9}{'contribution':>14}{'margin':>8}")
for name, price, fee_rate, uses in plans:
    fee, ai = round(price * fee_rate), cost * uses
    contrib = price - fee - ai
    margin = f"{contrib / price:.0%}" if price else "-"
    print(f"{name:<36}{price:>9}{fee:>7}{ai:>9.0f}{contrib:>14.0f}{margin:>8}")
print("\nThe thesis assumed LKR 20 per assessment (about 15 calls, with a 30% retry allowance).")
