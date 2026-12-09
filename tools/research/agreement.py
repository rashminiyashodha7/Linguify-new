"""Agreement between Linguify and human raters (thesis Chapter 8: validity, ablation and fairness).

Input: one CSV that has, per recording, the human scores and the Linguify scores, for example the output of
score_recordings.py with two columns added by the raters: human1, human2.

Reports, for every machine column (score_A ... score_D or any column you name):
  - human-human agreement (the ceiling): QWK, exact and adjacent agreement, Pearson r
  - machine vs the human mean: QWK, exact / adjacent (+-0.5 band or +-5 points), Pearson r, Spearman rho,
    mean absolute error, bias (machine - human) with Bland-Altman limits of agreement
  - the same machine-human difference per learner group (fairness), if --group is given
  - a Bland-Altman chart (SVG) for the main machine column
Benchmark often used for automated scoring (Williamson, Xi and Breyer, 2012): QWK >= 0.70 and no more than 0.10
below human-human agreement.

usage: python tools\\research\\agreement.py scores.csv --human human1,human2 --machine score_A,score_B,score_C,score_D
       [--group l1] [--scale ielts|cefr] [--svg bland_altman.svg]
Only the Python standard library is needed.
"""
import argparse
import csv
import math
import statistics as st


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def to_cat(x, scale):
    """Scores as ordered categories for kappa: half bands (IELTS) or 5-point bins (CEFR 0-100)."""
    return int(round(x * 2)) if scale == "ielts" else int(round(x / 5))


def qwk(a, b, scale):
    a, b = [to_cat(x, scale) for x in a], [to_cat(x, scale) for x in b]
    lo, hi = min(a + b), max(a + b)
    k = hi - lo + 1
    if k == 1:
        return 1.0
    obs = [[0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[x - lo][y - lo] += 1
    n = len(a)
    ra = [sum(r) for r in obs]
    cb = [sum(obs[i][j] for i in range(k)) for j in range(k)]
    num_ = den = 0.0
    for i in range(k):
        for j in range(k):
            w = (i - j) ** 2 / (k - 1) ** 2
            num_ += w * obs[i][j]
            den += w * ra[i] * cb[j] / n
    return 1 - num_ / den if den else 1.0


def pearson(a, b):
    ma, mb = st.mean(a), st.mean(b)
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb) if sa and sb else float("nan")


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def agree(a, b, scale):
    tol = 0.5 if scale == "ielts" else 5.0
    diff = [y - x for x, y in zip(a, b)]
    bias = st.mean(diff)
    sd = st.stdev(diff) if len(diff) > 1 else 0.0
    # exact / adjacent on the reporting grid (half bands or 5-point bins), so a human mean of 5.25 counts as 5.5
    cats = [(to_cat(x, scale), to_cat(y, scale)) for x, y in zip(a, b)]
    return {"n": len(a), "QWK": qwk(a, b, scale),
            "exact": sum(x == y for x, y in cats) / len(cats),
            "adjacent": sum(abs(x - y) <= 1 for x, y in cats) / len(cats),
            "pearson": pearson(a, b), "spearman": pearson(ranks(a), ranks(b)),
            "MAE": st.mean(abs(d) for d in diff), "bias": bias, "LoA": (bias - 1.96 * sd, bias + 1.96 * sd)}


def fmt(r):
    return (f"n={r['n']:3d}  QWK={r['QWK']:.3f}  exact={r['exact']:.0%}  adjacent={r['adjacent']:.0%}  "
            f"r={r['pearson']:.3f}  rho={r['spearman']:.3f}  MAE={r['MAE']:.2f}  bias={r['bias']:+.2f}  "
            f"LoA=[{r['LoA'][0]:+.2f}, {r['LoA'][1]:+.2f}]")


def bland_altman_svg(human, machine, path, title):
    means = [(h + m) / 2 for h, m in zip(human, machine)]
    diffs = [m - h for h, m in zip(human, machine)]
    bias, sd = st.mean(diffs), (st.stdev(diffs) if len(diffs) > 1 else 0)
    lo, hi = bias - 1.96 * sd, bias + 1.96 * sd
    W, H, P = 640, 400, 50
    x0, x1 = min(means), max(means)
    y0, y1 = min(diffs + [lo]) - 0.5, max(diffs + [hi]) + 0.5
    X = lambda v: P + (v - x0) / ((x1 - x0) or 1) * (W - 2 * P)
    Y = lambda v: H - P - (v - y0) / ((y1 - y0) or 1) * (H - 2 * P)
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="Arial" font-size="12">',
             f'<rect width="{W}" height="{H}" fill="white"/>',
             f'<text x="{W / 2}" y="20" text-anchor="middle" font-size="14">{title}</text>',
             f'<line x1="{P}" y1="{H - P}" x2="{W - P}" y2="{H - P}" stroke="black"/>',
             f'<line x1="{P}" y1="{P}" x2="{P}" y2="{H - P}" stroke="black"/>',
             f'<text x="{W / 2}" y="{H - 12}" text-anchor="middle">Mean of human and Linguify score</text>',
             f'<text x="14" y="{H / 2}" transform="rotate(-90 14 {H / 2})" text-anchor="middle">Linguify - human</text>']
    for v, label, dash in ((bias, f"bias {bias:+.2f}", ""), (lo, f"-1.96 SD {lo:+.2f}", "5,4"),
                           (hi, f"+1.96 SD {hi:+.2f}", "5,4"), (0, "", "2,2")):
        lines.append(f'<line x1="{P}" y1="{Y(v):.1f}" x2="{W - P}" y2="{Y(v):.1f}" stroke="#555" '
                     f'stroke-dasharray="{dash}"/>')
        if label:
            lines.append(f'<text x="{W - P - 4}" y="{Y(v) - 4:.1f}" text-anchor="end">{label}</text>')
    lines += [f'<circle cx="{X(m):.1f}" cy="{Y(d):.1f}" r="4" fill="#2563eb" fill-opacity="0.7"/>'
              for m, d in zip(means, diffs)]
    lines.append("</svg>")
    open(path, "w", encoding="utf-8").write("\n".join(lines))


ap = argparse.ArgumentParser()
ap.add_argument("csv")
ap.add_argument("--human", default="human1,human2")
ap.add_argument("--machine", default="score_A,score_B,score_C,score_D")
ap.add_argument("--group")
ap.add_argument("--scale", choices=["ielts", "cefr"], default="ielts")
ap.add_argument("--svg", default="bland_altman.svg")
a = ap.parse_args()
rows = list(csv.DictReader(open(a.csv, encoding="utf-8-sig")))
humans = [h for h in a.human.split(",") if h]
machines = [m for m in a.machine.split(",") if m and m in rows[0]]

if len(humans) >= 2:
    pairs = [(num(r[humans[0]]), num(r[humans[1]])) for r in rows]
    pairs = [p for p in pairs if None not in p]
    print("Human vs human (ceiling):     " + fmt(agree([p[0] for p in pairs], [p[1] for p in pairs], a.scale)))


def human_mean(r):
    vals = [num(r[h]) for h in humans if num(r.get(h)) is not None]
    return st.mean(vals) if vals else None


for m in machines:
    pairs = [(human_mean(r), num(r[m]), r.get(a.group) if a.group else None) for r in rows]
    pairs = [p for p in pairs if p[0] is not None and p[1] is not None]
    if not pairs:
        continue
    print(f"{m:>12} vs human mean:  " + fmt(agree([p[0] for p in pairs], [p[1] for p in pairs], a.scale)))
    if a.group:
        for g in sorted({p[2] for p in pairs}):
            sub = [p for p in pairs if p[2] == g]
            if len(sub) >= 2:
                print(f"{'':>14}{a.group}={g}: " + fmt(agree([p[0] for p in sub], [p[1] for p in sub], a.scale)))

if machines:
    main = machines[-1]
    pairs = [(human_mean(r), num(r[main])) for r in rows]
    pairs = [p for p in pairs if None not in p]
    if len(pairs) >= 3:
        bland_altman_svg([p[0] for p in pairs], [p[1] for p in pairs], a.svg, f"Bland-Altman: {main} vs human mean")
        print("chart:", a.svg)


# --- Does the review routing pick the right answers? (thesis 3.6.2, human in the loop) ---------------------
# If flagged answers, or answers whose three scoring runs disagreed, are further from the human raters, then
# sending them to a teacher is justified by evidence, not by assumption.
def _auc(pos, neg):
    """Probability that a random positive outranks a random negative (ties count half)."""
    if not pos or not neg:
        return None
    wins = sum(1.0 if p > n else 0.5 if p == n else 0.0 for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


main = "score_D" if "score_D" in rows[0] else (machines[-1] if machines else None)
if main and ("flags_D" in rows[0] or "spread_D" in rows[0]):
    big = 0.5 if a.scale == "ielts" else 10.0  # an error larger than half a band (or 10 points)
    data = []
    for r in rows:
        h, m = human_mean(r), num(r.get(main))
        if h is None or m is None:
            continue
        data.append({"err": abs(m - h), "flagged": bool((r.get("flags_D") or "").strip()),
                     "spread": num(r.get("spread_D"))})
    if len(data) >= 4:
        print(f"\nReview routing ({main}, n={len(data)}):")
        fl = [d["err"] for d in data if d["flagged"]]
        un = [d["err"] for d in data if not d["flagged"]]
        if fl and un:
            print(f"  mean |error|  flagged {st.mean(fl):.2f} (n={len(fl)})   not flagged {st.mean(un):.2f} "
                  f"(n={len(un)})   AUC flagged-vs-error {_auc(fl, un):.2f}")
        else:
            print(f"  flagged answers: {len(fl)} of {len(data)} (need both groups to compare)")
        sp = [d for d in data if d["spread"] is not None]
        if len(sp) >= 4:
            errs, spreads = [d["err"] for d in sp], [d["spread"] for d in sp]
            rho = pearson(ranks(spreads), ranks(errs))
            large = [d["spread"] for d in sp if d["err"] > big]
            small = [d["spread"] for d in sp if d["err"] <= big]
            auc = _auc(large, small)
            print(f"  run spread vs |error|: Spearman rho {rho:.2f}; AUC of spread for |error| > {big}: "
                  f"{auc:.2f}" if auc is not None else f"  run spread vs |error|: Spearman rho {rho:.2f}")
        print("  AUC 0.5 = no better than chance; above 0.7 = the routing finds the answers that need a person.")
