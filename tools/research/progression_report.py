"""Evidence from real use for placement, level targeting, regression handling and coaching.

Reads the learning database (no writes) and reports:
  1. Placement   the placement level of every learner; for learners with a second assessment, how often the
                 second session shows the same level (exact) or within one level (adjacent), a test-retest
                 check; with --human, agreement of the placement level with teacher-rated levels (exact,
                 adjacent, linear weighted kappa); and the test-retest noise SD from consecutive sessions
                 a few days apart, the figure that calibrates the level policy (LEVEL_NOISE_SD).
  2. Targeting   for every answer, the level the question was aimed at against the level the answer showed:
                 the share within one level is how often the questions suited the learner, overall and per
                 policy mode (placement, consolidate, stretch, recover).
  3. Decisions   the logged level events (placement, level up / down, drop detected, recovered) and the
                 number of sessions from a step down to the recovery.
  4. Trajectories one line per learner (pseudonymised), e.g. B1 B1 >B2 B2 v B1 ...
  5. Coaching    corrections proposed / kept / dropped by the checks, the share marked as possible
                 recognition errors, vocabulary kept.

usage (from "Linguify new"):
  linguify-learning-svc-main\\.venv\\Scripts\\python.exe tools\\research\\progression_report.py
      [--since 2026-11-27] [--human levels.csv] [--csv trajectories.csv] [--retest-days 7]
--human CSV columns: user_id, level (the teacher's CEFR rating of the learner at the first assessment).
"""
import argparse
import csv
import hashlib
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime

SVC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-learning-svc-main")
sys.path.insert(0, os.path.abspath(SVC))
os.chdir(os.path.abspath(SVC))
from app import create_app  # noqa: E402
from app.models import Progress, LevelEvent  # noqa: E402
from app.services import analytics_service as an, level_policy as lp, workplace as wpl  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--since", default="")
ap.add_argument("--human")
ap.add_argument("--csv")
ap.add_argument("--retest-days", type=int, default=7, help="max days between sessions for the test-retest pairs")
a = ap.parse_args()
L = lp.LEVELS


def pseud(uid):
    return "L" + hashlib.sha256(uid.encode()).hexdigest()[:6]


def pct(x, n):
    return f"{x / n:.0%} ({x}/{n})" if n else "-"


def weighted_kappa(pairs):
    k = len(L)
    n = len(pairs)
    if not n:
        return None
    obs = [[0] * k for _ in range(k)]
    for x, y in pairs:
        obs[L.index(x)][L.index(y)] += 1
    rows = [sum(r) for r in obs]
    cols = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    w = lambda i, j: abs(i - j) / (k - 1)  # noqa: E731
    po = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k)) / n
    pe = sum(w(i, j) * rows[i] * cols[j] for i in range(k) for j in range(k)) / n / n
    return 1 - po / pe if pe else None


app = create_app()
with app.app_context():
    since = datetime.fromisoformat(a.since) if a.since else datetime.min
    # the general level model only: workplace-track answers are analysed in workplace_divergence.py
    records = [r for r in Progress.query.all() if r.timestamp and r.timestamp >= since and wpl.track_of(r) == "general"]
    events = [e for e in LevelEvent.query.all() if e.created_at and e.created_at >= since]
by_user = defaultdict(list)
for r in records:
    by_user[r.user_id].append(r)
print(f"{len(records)} answers, {len(by_user)} learners since {a.since or 'the start'}; policy {lp.POLICY_VERSION}, "
      f"noise SD {lp.NOISE_SD:g}\n")

# 1. placement
states = {u: an.learner_state(rs) for u, rs in by_user.items()}
placed = {u: s for u, s in states.items() if s["status"] == "active"}
print("== 1. Placement")
print("   placement levels:", dict(sorted(Counter(s["placement"]["level"] for s in placed.values()).items())))
second = [(s["history"][0]["level"], s["history"][1]["level"]) for s in placed.values() if len(s["history"]) >= 2]
if second:
    exact = sum(x == y for x, y in second)
    adj = sum(abs(L.index(x) - L.index(y)) <= 1 for x, y in second)
    print(f"   second assessment at the placement level: exact {pct(exact, len(second))}, "
          f"within one level {pct(adj, len(second))}")
if a.human:
    human = {r["user_id"]: r["level"].strip().upper() for r in csv.DictReader(open(a.human, encoding="utf-8-sig"))}
    pairs = [(placed[u]["placement"]["level"], h) for u, h in human.items() if u in placed and h in L]
    if pairs:
        exact = sum(x == y for x, y in pairs)
        adj = sum(abs(L.index(x) - L.index(y)) <= 1 for x, y in pairs)
        kw = weighted_kappa(pairs)
        print(f"   against teacher levels (n={len(pairs)}): exact {pct(exact, len(pairs))}, adjacent "
              f"{pct(adj, len(pairs))}, linear weighted kappa {kw:.2f}" if kw is not None else "")
        print("   bias (Linguify level - teacher level, in levels):",
              f"{sum(L.index(x) - L.index(y) for x, y in pairs) / len(pairs):+.2f}")

# 1b. test-retest: consecutive complete sessions a few days apart, where the true level has hardly changed.
# The SD of their difference / sqrt(2) estimates the session-to-session noise SD, the figure LEVEL_NOISE_SD
# (level_policy.calibrate) and progression_simulation.py --sd need.
diffs = []
for u, rs in by_user.items():
    sess = [s for s in an.sessions_of(rs) if len(s["parts"]) == 3]
    for x, y in zip(sess, sess[1:]):
        if (y["date"] - x["date"]).days <= a.retest_days and x["pathway"] == y["pathway"]:
            diffs.append((y["raw"] - x["raw"]) * (1 if an.is_ielts(x["pathway"]) else 0.1))
if len(diffs) >= 2:
    m = sum(diffs) / len(diffs)
    sd = (sum((d - m) ** 2 for d in diffs) / (len(diffs) - 1)) ** 0.5 / 2 ** 0.5
    print(f"   test-retest: {len(diffs)} pairs of complete sessions within {a.retest_days} days; mean change "
          f"{m:+.2f} band, session noise SD {sd:.2f} band -> set LEVEL_NOISE_SD={sd:.2f} "
          f"(now {lp.NOISE_SD:g}){' (few pairs: report as provisional)' if len(diffs) < 30 else ''}")
else:
    print(f"   test-retest: fewer than two pairs of complete sessions within {a.retest_days} days")

# 2. targeting
print("\n== 2. Targeting: question level against the level the answer showed")
gaps, by_mode = Counter(), defaultdict(Counter)
for r in records:
    audit = r.audit or {}
    target = audit.get("target_level")
    if target not in L:
        continue
    mode = (audit.get("level_policy") or {}).get("mode", "before the level policy")
    if mode == "placement" and r.part == "part_1":
        mode = "placement staircase (Part 1)"
    gap = L.index(lp.level_of(r.effective_score, r.pathway)) - L.index(target)
    gaps[gap] += 1
    by_mode[mode][gap] += 1
total = sum(gaps.values())
if total:
    print(f"   answers with a target level: {total}")
    print("   gap (answer level - target level):", dict(sorted(gaps.items())))
    print(f"   within one level: {pct(sum(v for g, v in gaps.items() if abs(g) <= 1), total)}; exact: "
          f"{pct(gaps.get(0, 0), total)}")
    for mode, c in sorted(by_mode.items()):
        n = sum(c.values())
        print(f"   {mode:<32} n={n:<4} within one level {pct(sum(v for g, v in c.items() if abs(g) <= 1), n)}, "
              f"mean gap {sum(g * v for g, v in c.items()) / n:+.2f}")
else:
    print("   no answers with a stored target level yet")

# 3. decisions
print("\n== 3. Logged level decisions")
print("   events:", dict(Counter(e.event for e in events)))
recover_lengths = []
for s in placed.values():
    down = None
    for e in s["events"]:
        if e["event"] == "level_down" and down is None:
            down = e["index"]
        elif e["event"] == "recovered" and down is not None:
            recover_lengths.append(e["index"] - down)
            down = None
if recover_lengths:
    print(f"   sessions from a step down to the recovery: mean {sum(recover_lengths) / len(recover_lengths):.1f} "
          f"(n={len(recover_lengths)})")
print(f"   learners currently in recover mode: {sum(s['next']['mode'] == 'recover' for s in placed.values())}")

# 4. trajectories
print("\n== 4. Trajectories (working level after each assessment; > step up, v step down, ! drop alert)")
rows = []
for u, s in sorted(placed.items(), key=lambda kv: -len(kv[1]["history"])):
    parts = []
    for h in s["history"]:
        before, after = h["working_level_before"], h["working_level_after"]
        mark = "" if before in (None, after) else (">" if L.index(after) > L.index(before) else "v")
        parts.append(("!" if h.get("drop") else "") + mark + after)
    line = " ".join(parts)
    rows.append({"learner": pseud(u), "sessions": len(s["history"]), "placement": s["placement"]["level"],
                 "working_level": s["working_level"], "trend": s["trend"], "trajectory": line})
for r in rows[:25]:
    print(f"   {r['learner']}  {r['sessions']:>2} sessions  {r['trajectory']}")
if a.csv:
    with open(a.csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["learner"])
        w.writeheader()
        w.writerows(rows)
    print(f"   written {a.csv}")

# 5. coaching
print("\n== 5. Coaching checks")
coached = [r.coaching for r in records if isinstance(r.coaching, dict)]
if coached:
    v = [c.get("verification", {}) for c in coached]
    prop, kept = sum(x.get("corrections_proposed", 0) for x in v), sum(x.get("corrections_kept", 0) for x in v)
    dropped = Counter()
    for x in v:
        dropped.update(x.get("dropped", {}))
    unsure = sum(x.get("asr_uncertain", 0) for x in v)
    print(f"   answers with coaching: {len(coached)} of {len(records)}")
    print(f"   corrections kept {pct(kept, prop)}; dropped: {dict(dropped)}")
    print(f"   kept corrections marked as possible recognition errors: {pct(unsure, kept)}")
    vp, vk = sum(x.get("vocabulary_proposed", 0) for x in v), sum(x.get("vocabulary_kept", 0) for x in v)
    print(f"   vocabulary items kept {pct(vk, vp)}")
    types = Counter(c["type"] for co in coached for c in co.get("corrections", []))
    print("   correction types:", dict(types.most_common()))
    print("   validate the kept corrections with teachers: tools\\research\\correction_review.py export")
else:
    print("   no coached answers yet")
