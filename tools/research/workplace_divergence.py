"""Does the workplace / interview track measure something the general band does not? (the recruiter novelty)

For every learner with a general level and a workplace level measured close in time, it compares the two:
  - agreement: exact and adjacent level agreement, linear weighted kappa;
  - association: Pearson and Spearman correlation of the scores, on the IELTS band scale (CEFR scores are mapped
    through the level cut points, see to_band);
  - difference: mean difference (workplace - general) with its 95% confidence interval and Bland-Altman limits
    of agreement;
  - divergence: the share of learners whose workplace level differs from their general level by one level or
    more, and per CEFR workplace scale, the share below the learner's general level.
Reading: if the two agree closely, a general band is a fair first screen; if they diverge for a clear share of
learners, the workplace profile adds information a general band cannot give. Either outcome is a finding.

usage (from "Linguify new"):
  linguify-learning-svc-main\\.venv\\Scripts\\python.exe tools\\research\\workplace_divergence.py
      [--days 30] [--since 2026-11-27] [--csv pairs.csv]
--days: the general and workplace sessions compared are at most this many days apart.
"""
import argparse
import csv
import hashlib
import math
import os
import sys
from collections import defaultdict
from datetime import datetime

SVC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-learning-svc-main")
sys.path.insert(0, os.path.abspath(SVC))
os.chdir(os.path.abspath(SVC))
from app import create_app  # noqa: E402
from app.models import Progress  # noqa: E402
from app.services import analytics_service as an, workplace as wpl, level_policy as lp  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--days", type=int, default=30)
ap.add_argument("--since", default="")
ap.add_argument("--csv")
a = ap.parse_args()
L = lp.LEVELS


def to_band(score, pathway):
    """Scores on one scale: IELTS bands as they are; CEFR 0-100 scores mapped through the level cut points."""
    if an.is_ielts(pathway):
        return score
    c, b = lp.CUTS["CEFR"], lp.CUTS["IELTS"]
    for i in range(len(c) - 1):
        if score < c[i + 1] or i == len(c) - 2:
            return b[i] + (score - c[i]) / (c[i + 1] - c[i]) * (b[i + 1] - b[i])


def pearson(x, y):
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sx = math.sqrt(sum((v - mx) ** 2 for v in x))
    sy = math.sqrt(sum((v - my) ** 2 for v in y))
    return sum((u - mx) * (v - my) for u, v in zip(x, y)) / (sx * sy) if sx and sy else None


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def weighted_kappa(pairs):
    k, n = len(L), len(pairs)
    obs = [[0] * k for _ in range(k)]
    for x, y in pairs:
        obs[L.index(x)][L.index(y)] += 1
    rows = [sum(r) for r in obs]
    cols = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    w = lambda i, j: abs(i - j) / (k - 1)  # noqa: E731
    po = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k)) / n
    pe = sum(w(i, j) * rows[i] * cols[j] for i in range(k) for j in range(k)) / n / n
    return 1 - po / pe if pe else None


def pct(x, n):
    return f"{x / n:.0%} ({x}/{n})" if n else "-"


app = create_app()
with app.app_context():
    since = datetime.fromisoformat(a.since) if a.since else datetime.min
    records = [r for r in Progress.query.all() if r.timestamp and r.timestamp >= since]
by_user = defaultdict(list)
for r in records:
    by_user[r.user_id].append(r)

pairs, comp_rows = [], defaultdict(list)
for uid, rs in by_user.items():
    general, work = wpl.split(rs)
    g_sessions = an.sessions_of(general)
    w_sessions = [s for s in an.sessions_of(work) if len(s["parts"]) >= 2]
    if not g_sessions or not w_sessions:
        continue
    w = w_sessions[-1]
    near = [s for s in g_sessions if abs((s["date"] - w["date"]).days) <= a.days]
    if not near:
        continue
    g_raw = sum(s["raw"] for s in near[-2:]) / len(near[-2:])
    pathway = w["pathway"]
    g_level, w_level = an.level_of(g_raw, pathway), an.level_of(w["raw"], pathway)
    pairs.append({"learner": "L" + hashlib.sha256(uid.encode()).hexdigest()[:6], "pathway": pathway,
                  "general": round(to_band(g_raw, pathway), 2), "workplace": round(to_band(w["raw"], pathway), 2),
                  "general_level": g_level, "workplace_level": w_level,
                  "difference_levels": L.index(w_level) - L.index(g_level)})
    for p in w["parts"]:
        for c in wpl.competencies_of(p):
            comp_rows[c].append(L.index(an.level_of(p.effective_score, pathway)) - L.index(g_level))

n = len(pairs)
print(f"{n} learners with a general level and a workplace assessment within {a.days} days\n")
if n:
    x = [p["general"] for p in pairs]
    y = [p["workplace"] for p in pairs]
    lv = [(p["general_level"], p["workplace_level"]) for p in pairs]
    exact = sum(g == w for g, w in lv)
    adj = sum(abs(L.index(g) - L.index(w)) <= 1 for g, w in lv)
    print("== Agreement of levels")
    print(f"   exact {pct(exact, n)}, within one level {pct(adj, n)}"
          + (f", linear weighted kappa {weighted_kappa(lv):.2f}" if n >= 2 and weighted_kappa(lv) is not None else ""))
    if n >= 3:
        r, rho = pearson(x, y), pearson(ranks(x), ranks(y))
        print("== Association of scores (IELTS band scale)")
        print(f"   Pearson r {r:.2f}" if r is not None else "   Pearson r -", end="")
        print(f", Spearman rho {rho:.2f}" if rho is not None else "")
    d = [w - g for g, w in zip(x, y)]
    md = sum(d) / n
    sd = math.sqrt(sum((v - md) ** 2 for v in d) / (n - 1)) if n > 1 else 0.0
    half = 1.96 * sd / math.sqrt(n) if n > 1 else 0.0
    print("== Difference (workplace - general, bands)")
    print(f"   mean {md:+.2f} (95% CI {md - half:+.2f} to {md + half:+.2f}); Bland-Altman limits "
          f"{md - 1.96 * sd:+.2f} to {md + 1.96 * sd:+.2f}")
    div = sum(abs(p["difference_levels"]) >= 1 for p in pairs)
    print(f"== Divergence: workplace level differs from the general level by one level or more for {pct(div, n)} "
          f"(below: {sum(p['difference_levels'] < 0 for p in pairs)}, above: {sum(p['difference_levels'] > 0 for p in pairs)})")
    print("== Per CEFR workplace scale: answers below the learner's general level")
    for c, diffs in sorted(comp_rows.items()):
        print(f"   {c:<22} {pct(sum(v < 0 for v in diffs), len(diffs))}, mean {sum(diffs) / len(diffs):+.2f} levels")
    if n < 30:
        print(f"\n   n = {n}: report as provisional; about 30 or more learners are needed for stable estimates.")
if a.csv and pairs:
    with open(a.csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(pairs[0]))
        w.writeheader()
        w.writerows(pairs)
    print(f"written {a.csv}")
