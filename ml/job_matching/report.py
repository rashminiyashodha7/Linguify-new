"""Render the training evidence as one self-contained page: ml/job_matching/reports/report.html.

Reads reports/metrics.json, environment.json and curves.json (written by train.py). Charts are inline SVG (no
library, opens offline); every chart has a table with the same numbers.

Run from "Linguify new":  python ml/job_matching/report.py
"""
import html
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "reports")
m = json.load(open(os.path.join(R, "metrics.json"), encoding="utf-8"))
env = json.load(open(os.path.join(R, "environment.json"), encoding="utf-8"))
cur = json.load(open(os.path.join(R, "curves.json"), encoding="utf-8"))
NAMES = {"gradient_boosting": "Gradient boosting", "random_forest": "Random forest",
         "logistic_regression": "Logistic regression", "rule_baseline": "Rule baseline",
         "level_only_model": "Level-only model (old design)"}
e = html.escape


def hbar(rows, vmax, fmt, width=620, unit=""):
    """Horizontal bars: rows = [(label, value, note)]. Single series, 20px bars, 4px rounded data end."""
    lw, rh, pad = 230, 34, 8
    plot = width - lw - 70
    h = len(rows) * rh + pad * 2
    out = [f'<svg viewBox="0 0 {width} {h}" width="100%" style="max-width:{width}px" role="img" class="chart">']
    for i, (label, v, note) in enumerate(rows):
        y = pad + i * rh + 7
        w = max(2, plot * v / vmax)
        out.append(f'<text x="{lw - 10}" y="{y + 14}" text-anchor="end" class="lbl">{e(label)}</text>')
        out.append(f'<g class="mark"><title>{e(label)}: {fmt(v)}{unit}{(" - " + note) if note else ""}</title>'
                   f'<rect x="{lw}" y="{y - 4}" width="{plot + 60}" height="28" fill="transparent"/>'
                   f'<path d="M{lw},{y} h{w - 4} a4,4 0 0 1 4,4 v12 a4,4 0 0 1 -4,4 h-{w - 4} z" class="bar"/></g>')
        out.append(f'<text x="{lw + w + 6}" y="{y + 14}" class="val">{fmt(v)}{unit}</text>')
    out.append(f'<line x1="{lw}" x2="{lw}" y1="{pad}" y2="{h - pad}" class="axis"/></svg>')
    return "".join(out)


def xy(points, xlab, ylab, ref=True, dots=False, size=340):
    """A square 0..1 plot with a dashed y = x reference: the ROC curve or the calibration points."""
    p, s = 44, size - 60
    X = lambda v: p + v * s  # noqa: E731
    Y = lambda v: p - 30 + s - v * s + 10  # noqa: E731
    out = [f'<svg viewBox="0 0 {size} {size}" width="{size}" role="img" class="chart">']
    for t in (0, 0.25, 0.5, 0.75, 1):
        out.append(f'<line x1="{X(0)}" x2="{X(1)}" y1="{Y(t)}" y2="{Y(t)}" class="grid"/>')
        out.append(f'<text x="{X(0) - 6}" y="{Y(t) + 4}" text-anchor="end" class="tick">{t:g}</text>')
        out.append(f'<text x="{X(t)}" y="{Y(0) + 16}" text-anchor="middle" class="tick">{t:g}</text>')
    if ref:
        out.append(f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(1)}" y2="{Y(1)}" class="ref"/>')
    if dots:
        for a, b, n in points:
            out.append(f'<g class="mark"><title>predicted {a:.2f}, observed {b:.2f} (n = {n})</title>'
                       f'<circle cx="{X(a)}" cy="{Y(b)}" r="12" fill="transparent"/>'
                       f'<circle cx="{X(a)}" cy="{Y(b)}" r="5" class="dot"/></g>')
    else:
        d = " ".join(f'{"M" if i == 0 else "L"}{X(a):.1f},{Y(b):.1f}' for i, (a, b) in enumerate(points))
        out.append(f'<path d="{d}" class="line"/>')
        for a, b in points[::4]:
            out.append(f'<g class="mark"><title>{xlab} {a:.3f}, {ylab} {b:.3f}</title>'
                       f'<circle cx="{X(a)}" cy="{Y(b)}" r="9" fill="transparent"/></g>')
    out.append(f'<text x="{X(0.5)}" y="{size - 4}" text-anchor="middle" class="lbl">{e(xlab)}</text>')
    out.append(f'<text transform="translate(12 {Y(0.5)}) rotate(-90)" text-anchor="middle" class="lbl">{e(ylab)}</text>')
    out.append("</svg>")
    return "".join(out)


def table(head, rows):
    th = "".join(f"<th>{e(str(h))}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c if str(c).startswith('<') else e(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


t = m["test"]
ch = m["chosen"]
rk = m["ranking"]
ds = m["dataset"]
models = ["gradient_boosting", "random_forest", "logistic_regression", "level_only_model", "rule_baseline"]
f1_rows = [(NAMES[k] + (" (deployed)" if k == ch else ""), t[k]["f1"], f"AUC {t[k]['roc_auc']}") for k in models]
div_rows = [("Old model (level only, 34 IT jobs)", rk["old_model"]["distinct_top3_lists"], f"{rk['old_model']['candidates_with_output']} candidates with output"),
            ("Rule baseline", rk["rule_baseline"]["distinct_top3_lists"], ""),
            ("New model (deployed)", rk["new_model"]["distinct_top3_lists"], f"of {rk['new_model']['candidates']} test candidates")]
cm = t[ch]["confusion"]
tile = lambda v, l: f'<div class="tile"><div class="tv">{v}</div><div class="tl">{l}</div></div>'  # noqa: E731

body = f"""
<header>
 <p class="eyebrow">Linguify · evidence pack · {e(m['version'])}</p>
 <h1>Role-fit model for English-intensive jobs in Sri Lanka</h1>
 <p class="lead">Training and evaluation of the model that suggests job roles and seniority from a learner's measured
 spoken English. It replaces a level-only model that gave every candidate at one level the same three IT jobs.
 <strong>All candidates in this report are simulated</strong> (no hiring outcomes exist for these roles); the
 simulation, its assumptions and the labelling rule are in <code>README.md</code> and <code>generate_dataset.py</code>.</p>
</header>
<section class="tiles">
 {tile(f"{t[ch]['f1']:.3f}", "F1 on held-out test candidates")}
 {tile(f"{t[ch]['roc_auc']:.3f}", "ROC-AUC (test)")}
 {tile(f"{rk['new_model']['hit_at_3_when_a_role_fits'] * 100:.1f}%", "top-3 contains a role that truly fits*")}
 {tile(f"{rk['new_model']['distinct_top3_lists']} vs {rk['old_model']['distinct_top3_lists']}", "different top-3 lists: new vs old model")}
</section>
<p class="fine">* among the {rk['new_model']['candidates_with_a_fitting_role']} test candidates for whom at least one role tier fits
(below B1 no professional tier fits, by design).</p>

<section><h2>1. Which algorithm</h2>
<p>Five-fold cross-validation on the training candidates (grouped by candidate), then one evaluation on the test candidates.
Models within one standard deviation of the best cross-validated AUC count as equivalent; the smallest is deployed
(one-standard-error rule). Equivalent: {', '.join(NAMES[k] for k in m['equivalent_by_cv'])}.</p>
<figure>{hbar(f1_rows, 1.0, lambda v: f"{v:.3f}")}<figcaption>F1 on the test candidates (simulated), each model at its validation-chosen threshold.</figcaption></figure>
{table(["Model", "CV F1 (mean ± SD)", "CV ROC-AUC (mean ± SD)"], [[NAMES[k], f"{v['f1_mean']} ± {v['f1_sd']}", f"{v['roc_auc_mean']} ± {v['roc_auc_sd']}"] for k, v in m['cross_validation'].items()])}
{table(["Model (test)", "Threshold", "Accuracy", "Precision", "Recall", "F1", "ROC-AUC", "PR-AUC", "Brier", "ECE"],
       [[NAMES[k], t[k]['threshold'], t[k]['accuracy'], t[k]['precision'], t[k]['recall'], t[k]['f1'], t[k]['roc_auc'], t[k]['pr_auc'], t[k]['brier'], t[k]['ece']] for k in models])}
</section>

<section><h2>2. The deployed model on the test candidates</h2>
<div class="two">
<figure>{xy(cur['roc'], 'False-positive rate', 'True-positive rate')}<figcaption>ROC curve (AUC {t[ch]['roc_auc']}); dashed line: chance.</figcaption></figure>
<figure>{xy([(c['predicted'], c['observed'], c['n']) for c in cur['calibration']], 'Predicted probability', 'Observed share that fits', dots=True)}
<figcaption>Calibration: points on the dashed line mean the probabilities can be read at face value (ECE {t[ch]['ece']}).</figcaption></figure>
</div>
<h3>Confusion matrix (threshold {m['threshold']})</h3>
{table(["", "Predicted: fits", "Predicted: does not fit"], [["Truly fits", cm['tp'], cm['fn']], ["Does not fit", cm['fp'], cm['tn']]])}
<div class="two">
<div><h3>By seniority tier</h3>{table(["Tier", "F1", "Pairs"], [[k, v['f1'], v['n']] for k, v in m['by_tier'].items()])}</div>
<div><h3>By required level</h3>{table(["Level", "F1", "Accuracy", "Pairs"], [[k, v['f1'], v['accuracy'], v['n']] for k, v in m['by_required_level'].items()])}</div>
</div>
<h3>What the model relies on (feature importance)</h3>
{table(["Feature", "Importance: drop in ROC-AUC when the feature is shuffled"], sorted([[k, v] for k, v in (m['feature_importance'] or {}).items()], key=lambda r: -r[1]))}
</section>

<section><h2>3. Recommendations: accuracy and the bias fix</h2>
<p>The serving code (<code>job_fit.top_roles</code>) suggested three roles for each test candidate; each suggestion was checked
against the candidate's true fit. The old model's problem was that its only input was the CEFR level, so everyone at a level got
the same list.</p>
<figure>{hbar(div_rows, max(r[1] for r in div_rows), lambda v: f"{v:g}")}<figcaption>Number of different top-3 lists across the
{rk['new_model']['candidates']} test candidates (simulated). More lists = suggestions that follow each candidate's own strengths.</figcaption></figure>
{table(["", "Precision@3", "Hit@3 (all)", "Hit@3 (a role fits)", "Different lists", "Roles ever suggested", "Same-level similarity (Jaccard) by level"],
       [[n, v.get('precision_at_3', '—'), v.get('hit_at_3', '—'), v.get('hit_at_3_when_a_role_fits', '—'), v['distinct_top3_lists'],
         f"{v.get('roles_ever_suggested', v.get('occupations_ever_suggested'))} of {v.get('roles_in_catalogue', v.get('occupations_in_model'))}",
         ', '.join(f'{a} {b}' for a, b in v['same_level_jaccard'].items())]
        for n, v in [("New model", rk['new_model']), ("Rule baseline", rk['rule_baseline']), ("Old model", rk['old_model'])]])}
<p class="fine">Same-level similarity 1.0 means every candidate at that level received the identical three roles.</p>
</section>

<section><h2>4. Robustness</h2>
<p>New simulated candidates whose measurement error is {m['robustness']['measurement_error_factor']}× larger than assumed in training.</p>
{table(["", "F1", "ROC-AUC", "Accuracy"], [[n, m['robustness'][k]['f1'], m['robustness'][k]['roc_auc'], m['robustness'][k]['accuracy']] for n, k in [("Deployed model", "new_model"), ("Rule baseline", "rule_baseline")]])}
</section>

<section><h2>5. Dataset and environment</h2>
{table(["Item", "Value"], [["Candidates", f"{ds['candidates']} (train {ds['splits']['train']}, validation {ds['splits']['valid']}, test {ds['splits']['test']})"],
 ["Candidate × role-tier pairs", ds['pairs']], ["Share of pairs that fit", ds['positive_share']], ["Role tiers in the catalogue", ds['role_tiers']],
 ["Catalogue", ds['catalogue']], ["Random seed", ds['seed']]])}
{table(["Environment", "Value"], [[k, v if not isinstance(v, dict) else '<br>'.join(f'{a}: <code>{b[:16]}…</code>' for a, b in v.items())] for k, v in env.items()])}
<p class="fine">Reproduce: <code>python ml/job_matching/build_catalogue.py</code> → <code>generate_dataset.py</code> → <code>train.py</code> → <code>report.py</code>
(portal virtual environment). The SHA-256 hashes identify the exact data and model files.</p>
</section>
"""

page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Linguify role-fit model: training evidence</title><style>
.viz-root{{color-scheme:light;--surface-1:#ffffff;--surface-2:#f5f6f8;--text-primary:#191919;--text-secondary:#666666;--line:#e3e5e8;--series-1:#257de0}}
@media (prefers-color-scheme:dark){{:root:where(:not([data-theme="light"])) .viz-root{{color-scheme:dark;--surface-1:#191919;--surface-2:#222326;--text-primary:#efefef;--text-secondary:#9c9c9c;--line:#34363a;--series-1:#338ced}}}}
body{{margin:0}} .viz-root{{background:var(--surface-1);color:var(--text-primary);font:15px/1.55 system-ui,-apple-system,Segoe UI,sans-serif;padding:32px;max-width:1080px;margin:auto}}
h1{{font-size:28px;margin:4px 0 8px}} h2{{font-size:20px;margin:36px 0 8px;border-top:1px solid var(--line);padding-top:24px}} h3{{font-size:15px;margin:18px 0 6px}}
.eyebrow{{color:var(--text-secondary);font-size:13px;margin:0}} .lead{{max-width:760px}} .fine{{color:var(--text-secondary);font-size:13px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-top:20px}}
.tile{{background:var(--surface-2);border-radius:12px;padding:16px}} .tv{{font-size:28px;font-weight:700}} .tl{{color:var(--text-secondary);font-size:13px}}
.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:24px}} figure{{margin:12px 0}} figcaption{{color:var(--text-secondary);font-size:13px}}
.chart .bar,.chart .dot{{fill:var(--series-1)}} .chart .line{{fill:none;stroke:var(--series-1);stroke-width:2}} .chart .ref{{stroke:var(--text-secondary);stroke-dasharray:4 4;stroke-width:1}}
.chart .grid{{stroke:var(--line);stroke-width:1}} .chart .axis{{stroke:var(--text-secondary);stroke-width:1}} .chart text{{fill:var(--text-primary);font-size:12px}}
.chart .tick{{fill:var(--text-secondary);font-size:11px}} .chart .val{{fill:var(--text-primary);font-weight:600}} .mark:hover .bar,.mark:hover+.dot{{opacity:.8}}
.tw{{overflow-x:auto;margin:10px 0}} table{{border-collapse:collapse;font-size:13px;min-width:100%}} th,td{{text-align:left;padding:6px 10px;border-bottom:1px solid var(--line);white-space:nowrap}}
th{{color:var(--text-secondary);font-weight:600}} code{{font-size:12px}}
</style></head><body><main class="viz-root">{body}</main></body></html>"""
open(os.path.join(R, "report.html"), "w", encoding="utf-8").write(page)
print("wrote", os.path.join(R, "report.html"))
