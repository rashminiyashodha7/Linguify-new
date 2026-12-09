"""Monte Carlo test of the level policy under scoring noise.

Simulated learners have a known true score in every session; the observed session score is the true score plus
Gaussian noise. --sd takes one or more SDs: 0.30 band is the scorer noise measured in E2 (three-run median, mid
band); real session-to-session variation also includes the learner's day-to-day variation and the topic, so
larger values (0.5, 0.75) are the realistic range until the human-agreement and test-retest studies give the
figure. Session scores are means of three part scores, so they are not rounded. For each SD:

  flat      a learner who does not change: how often the policy moves them anyway (false level changes) and
            how often it shows a false drop alert, within --sessions sessions
  drop      a learner who falls one CEFR level at session 5: how often the drop is detected, after how many
            sessions, and how often the working level follows
  rise      a learner who improves steadily by one level over the run: how far the policy lags
  recovery  a drop followed by a return: how often the policy returns to the earlier level
  targeting share of sessions aimed at the true level, and within one level

usage (from "Linguify new"; no services needed):
  python tools\\research\\progression_simulation.py [--runs 2000] [--sd 0.3,0.5,0.75] [--pathway IELTS]
"""
import argparse
import importlib.util
import os
import random
from statistics import mean

_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-learning-svc-main", "app",
                     "services", "level_policy.py")
_spec = importlib.util.spec_from_file_location("level_policy", _PATH)
lp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lp)

ap = argparse.ArgumentParser()
ap.add_argument("--runs", type=int, default=2000)
ap.add_argument("--sd", default="0.3,0.5,0.75", help="session-score noise SDs (IELTS bands; x10 for CEFR)")
ap.add_argument("--pathway", default="IELTS")
ap.add_argument("--sessions", type=int, default=10)
ap.add_argument("--seed", type=int, default=1)
a = ap.parse_args()
ielts = a.pathway.upper() == "IELTS"
cuts = lp.CUTS[lp.scale(a.pathway)]
mid = {lv: (cuts[i] + cuts[i + 1]) / 2 for i, lv in enumerate(lp.LEVELS)}  # middle of each level band
top = 9.0 if ielts else 100.0
n, S = a.runs, a.sessions


def observe(true_scores, sd):
    return [{"session_id": f"s{i}", "raw": min(top, max(0.0, random.gauss(t, sd))), "criteria": {}, "metrics": {}}
            for i, t in enumerate(true_scores)]


def run(true_scores, sd):
    history, events, _, _ = lp.replay(observe(true_scores, sd), a.pathway)
    return history, events


def scenarios(sd):
    rows = []
    for lv in ("B1", "B2", "C1"):
        moves = alarms = exact = 0
        for _ in range(n):
            h, ev = run([mid[lv]] * S, sd)
            moves += any(e["event"] in ("level_up", "level_down") for e in ev)
            alarms += any(e["event"] == "drop_detected" for e in ev)
            exact += sum(x["working_level_after"] == lv for x in h)
        rows += [(f"flat {lv}: learners moved off their level at least once", moves / n),
                 (f"flat {lv}: learners shown a false drop alert at least once", alarms / n),
                 (f"flat {lv}: sessions at the true level", exact / (n * S))]
    detected = followed = 0
    delays = []
    for _ in range(n):
        h, ev = run([mid["C1"]] * 4 + [mid["B2"]] * (S - 4), sd)
        detected += any(e["event"] == "drop_detected" and e["index"] >= 4 for e in ev)
        down = [e["index"] for e in ev if e["event"] == "level_down" and e["index"] >= 4]
        if down:
            followed += 1
            delays.append(down[0] - 3)
    rows += [("real drop C1 -> B2: drop alert shown", detected / n),
             ("real drop C1 -> B2: working level followed it down", followed / n),
             ("real drop C1 -> B2: sessions until it followed (1 = at once)", mean(delays) if delays else None)]
    lags = []
    for _ in range(n):
        true = [mid["B1"] + (mid["B2"] - mid["B1"]) * i / (S - 1) for i in range(S)]
        h, _ = run(true, sd)
        lags.append(mean(lp.LEVELS.index(lp.level_of(t, a.pathway)) - lp.LEVELS.index(x["working_level_after"])
                         for t, x in zip(true, h)))
    rows.append(("steady rise B1 -> B2: mean lag in levels (+ = behind)", mean(lags)))
    recovered = 0
    for _ in range(n):
        h, _ = run([mid["C1"]] * 3 + [mid["B2"]] * 3 + [mid["C1"]] * (S - 6), sd)
        recovered += h[-1]["working_level_after"] == "C1"
    rows.append(("drop then recovery: back at C1 by the last session", recovered / n))
    within0 = within1 = total = 0
    for _ in range(n):
        start = random.uniform(cuts[2], cuts[5])
        slope = random.uniform(-0.15, 0.25) * (1 if ielts else 10)
        true = [min(top - 0.01, max(0.0, start + slope * i)) for i in range(S)]
        h, _ = run(true, sd)
        for t, x in zip(true[1:], h[:-1]):  # the level the next session's questions were aimed at
            gap = abs(lp.LEVELS.index(lp.level_of(t, a.pathway)) - lp.LEVELS.index(x["working_level_after"]))
            within0 += gap == 0
            within1 += gap <= 1
            total += 1
    rows += [("random learners: next session aimed at the true level", within0 / total),
             ("random learners: next session within one level", within1 / total)]
    return rows


sds = [float(x) for x in a.sd.split(",")]
production = lp.NOISE_SD
print(f"{n} simulated learners per scenario, {S} sessions each, policy {lp.POLICY_VERSION}, {a.pathway}")
for title, calibrated in ((f"A. production thresholds (calibrated to SD {production:g})", False),
                          ("B. thresholds calibrated to each noise SD (LEVEL_NOISE_SD = that SD)", True)):
    results, settings = [], []
    for sd in sds:
        lp.calibrate(sd if calibrated else production)
        settings.append(f"{lp.CHANGE['IELTS']:g}/{lp.HYSTERESIS['IELTS']:g}/{lp.WINDOW}")
        random.seed(a.seed)
        results.append(scenarios(sd * (1 if ielts else 10)))
    print(f"\n{title}")
    print(f"{'noise SD (IELTS bands)':<66}" + "".join(f"{sd:>12g}" for sd in sds))
    print(f"{'thresholds: change / hysteresis / window':<66}" + "".join(f"{x:>12}" for x in settings))
    for i, (label, _) in enumerate(results[0]):
        vals = [r[i][1] for r in results]
        fmt = (lambda v: f"{v:>12.2f}") if "sessions until" in label or "lag" in label else (lambda v: f"{v:>12.1%}")
        print(f"{label:<66}" + "".join(fmt(v) if v is not None else f"{'-':>12}" for v in vals))
lp.calibrate(production)
print("\nReport the column for the noise SD the test-retest study measures; the scenario tests "
      "(test_level_policy.py) prove the decisions themselves.")
