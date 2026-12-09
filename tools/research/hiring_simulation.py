"""E1. Does treating English as a verified hurdle (instead of a ranking) cut wasted hiring effort?

Monte Carlo simulation of a hiring pipeline with a large applicant pool (the "10,000 eligible candidates" case).
Each candidate has a true English ability E and a true technical ability T, standard normal, correlated rho.
A hire needs both: E >= cE (the role's English requirement) and T >= cT. Base rates set the cut points.

  Linguify's English estimate   Eobs = E + error, error ~ N(0, sem)      (sem in SD units; 0.35 ~ reliability .89)
  CV / technical screen signal  Tcv  = T + error, error ~ N(0, cv_noise) (a weak, cheap signal)
  technical test                expensive (staff minutes), reveals T exactly; the interview then confirms E

Strategies (process candidates in order until H qualified hires are found):
  S1 rank_english     sort everyone by Eobs, technical-test from the top        (ranking by English score)
  S2 english_filter   keep Eobs >= cE (point cut-off), technical-test them in random order
  S3 verify_shortlist order by the CV screen (each reviewed profile costs cv_minutes); verify English with the
                      three-way decision: meets -> technical test, below -> stop, borderline -> one retest
                      (screening task) then the point cut-off                  (the proposed hurdle design)
  S4 interest_signals S3 run only on candidates who signalled interest; a candidate signals when their own
                      (noisy) view of their technical fit and their English decision are both favourable

Outcomes per H hires: technical tests, wasted tests (tested, not hired), profiles reviewed, retests, staff hours,
and English decision errors (qualified-in-English candidates dropped on English; tested candidates truly below).

Literature: multiple-hurdle selection and the order of hurdles (Schmidt & Hunter, 1998; De Corte, Lievens &
Sackett, 2007); preference signalling in congested markets (Coles, Kushnir & Niederle, 2013); decisions with
measurement error near a cut point (AERA/APA/NCME Standards, 2014).

usage (any of the service environments; standard library only):
  python tools\\research\\hiring_simulation.py [--n 1000 10000] [--rho 0 0.2 0.4] [--reps 200] [--hires 10]
      [--p-english 0.5] [--p-tech 0.2] [--sem 0.35] [--z 1.0] [--cv-noise 1.0] [--csv results.csv] [--seed 7]
"""
import argparse
import csv
import math
import random
import statistics
from statistics import NormalDist

ND = NormalDist()


def make_pool(rng, n, rho, sem, cv_noise):
    pool = []
    for _ in range(n):
        e = rng.gauss(0, 1)
        t = rho * e + math.sqrt(1 - rho * rho) * rng.gauss(0, 1)
        pool.append({"E": e, "T": t, "Eobs": e + rng.gauss(0, sem), "Tcv": t + rng.gauss(0, cv_noise),
                     "self": t + rng.gauss(0, 0.7)})
    return pool


def run(order, a, ce, ct, rng, three_way, cv_cost):
    """Walks the ordered candidates until H hires; returns the counts."""
    out = dict(tests=0, wasted=0, reviewed=0, retests=0, hires=0, e_false_drop=0, e_false_pass=0, considered=0)
    for c in order:
        if out["hires"] >= a.hires:
            break
        out["considered"] += 1
        if cv_cost:
            out["reviewed"] += 1
        if three_way:
            se = a.sem
            if c["Eobs"] - a.z * se >= ce:
                passed = True
            elif c["Eobs"] + a.z * se < ce:
                passed = False
            else:  # borderline: one retest, then the mean of two answers against the cut point
                out["retests"] += 1
                passed = (c["Eobs"] + c["E"] + rng.gauss(0, a.sem)) / 2 >= ce
            if not passed:
                out["e_false_drop"] += c["E"] >= ce
                continue
        out["tests"] += 1
        out["e_false_pass"] += c["E"] < ce
        if c["T"] >= ct and c["E"] >= ce:
            out["hires"] += 1
        else:
            out["wasted"] += 1
    return out


def strategies(pool, a, ce, ct, rng):
    s1 = sorted(pool, key=lambda c: -c["Eobs"])
    s2 = [c for c in pool if c["Eobs"] >= ce]
    rng.shuffle(s2)
    s3 = sorted(pool, key=lambda c: -c["Tcv"])
    signal = [c for c in pool if c["self"] >= ct - 0.3 and c["Eobs"] + a.z * a.sem >= ce]
    s4 = sorted(signal, key=lambda c: -c["Tcv"])
    return {"S1 rank_english": run(s1, a, ce, ct, rng, False, False),
            "S2 english_filter": run(s2, a, ce, ct, rng, False, False),
            "S3 verify_shortlist": run(s3, a, ce, ct, rng, True, True),
            "S4 interest_signals": {**run(s4, a, ce, ct, rng, True, True), "pool_seen": len(signal)}}


def minutes(r, a):
    return r["tests"] * a.test_minutes + r["reviewed"] * a.cv_minutes + r["retests"] * a.retest_minutes \
        + r["considered"] * a.verify_minutes


def ci(xs):
    if len(xs) < 2:
        return (xs[0], xs[0]) if xs else (None, None)
    m, sd = statistics.mean(xs), statistics.stdev(xs)
    h = 1.96 * sd / math.sqrt(len(xs))
    return m - h, m + h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, nargs="+", default=[1000, 10000])
    ap.add_argument("--rho", type=float, nargs="+", default=[0.0, 0.2, 0.4])
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--hires", type=int, default=10)
    ap.add_argument("--p-english", type=float, default=0.5, help="share of the pool truly meeting the English cut")
    ap.add_argument("--p-tech", type=float, default=0.2, help="share truly meeting the technical cut")
    ap.add_argument("--sem", type=float, default=0.35)
    ap.add_argument("--z", type=float, default=1.0)
    ap.add_argument("--cv-noise", type=float, default=1.0)
    ap.add_argument("--test-minutes", type=float, default=90, help="staff minutes per technical test")
    ap.add_argument("--cv-minutes", type=float, default=3, help="staff minutes per CV review")
    ap.add_argument("--retest-minutes", type=float, default=5, help="staff minutes to send and read a retest")
    ap.add_argument("--verify-minutes", type=float, default=0.5, help="staff minutes to read a decision")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--csv")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    ce, ct = ND.inv_cdf(1 - a.p_english), ND.inv_cdf(1 - a.p_tech)
    rows = []
    print(f"H = {a.hires} hires; P(English) = {a.p_english}, P(technical) = {a.p_tech}; SEM = {a.sem} SD; z = {a.z}; "
          f"CV noise = {a.cv_noise}; {a.reps} replications per cell\n")
    for n in a.n:
        for rho in a.rho:
            agg = {}
            for _ in range(a.reps):
                for name, r in strategies(make_pool(rng, n, rho, a.sem, a.cv_noise), a, ce, ct, rng).items():
                    agg.setdefault(name, []).append({**r, "hours": minutes(r, a) / 60})
            print(f"== pool {n}, correlation English-technical {rho}")
            print(f"   {'strategy':<20} {'hours':>8} {'95% CI':>17} {'tests':>7} {'wasted':>7} {'reviewed':>9} "
                  f"{'retests':>8} {'hires':>6} {'Eng. false drop':>16} {'Eng. false pass':>16}")
            for name, rs in agg.items():
                hours = [r["hours"] for r in rs]
                lo, hi = ci(hours)
                mean = {k: statistics.mean(r[k] for r in rs) for k in rs[0] if isinstance(rs[0][k], (int, float))}
                print(f"   {name:<20} {mean['hours']:>8.1f} {f'{lo:.1f}-{hi:.1f}':>17} {mean['tests']:>7.1f} "
                      f"{mean['wasted']:>7.1f} {mean['reviewed']:>9.1f} {mean['retests']:>8.1f} {mean['hires']:>6.1f} "
                      f"{mean['e_false_drop']:>16.2f} {mean['e_false_pass']:>16.2f}")
                rows.append({"pool": n, "rho": rho, "strategy": name, "hours_mean": round(mean["hours"], 2),
                             "hours_ci_low": round(lo, 2), "hours_ci_high": round(hi, 2),
                             **{k: round(v, 3) for k, v in mean.items() if k != "hours"}})
            print()
    print("Reading: S1 spends technical tests on the best English speakers, most of whom fail the technical bar when "
          "rho is low; S3/S4 test the technically promising first and use English as a cheap, uncertainty-aware "
          "hurdle. Report the assumptions (costs, noise, base rates) with the results; vary them (sensitivity).")
    if a.csv and rows:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"written {a.csv}")


if __name__ == "__main__":
    main()
