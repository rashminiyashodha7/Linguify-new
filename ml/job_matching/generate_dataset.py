"""Generate the role-fit dataset (ml/job_matching/data/).

There are no hiring outcomes for Sri Lankan English-intensive roles that could serve as labels, so the dataset is
simulated, with every assumption written down here and in README.md (section "Dataset"):

1. Candidates (simulated learners). A true overall spoken-English position theta on the continuous CEFR scale
   (A1 = 1 ... C2 = 6) is drawn from N(3.8, 0.9), clipped to [1.5, 6.4]: most Sri Lankan job-seeking learners are
   at B1-B2. Each criterion (fluency, vocabulary, grammar) = theta + N(0, 0.35), and each of the six CEFR workplace
   scales = theta + N(0, 0.45): real learners are uneven, which is what lets two B2 candidates differ.
2. Measurement (what Linguify observes). The overall level averages the last three sessions, each with a standard
   error of 0.35 level units (about half an IELTS band, the size of the scoring variation reported by
   tools/research/consistency_test.py), so SE = 0.35 / sqrt(min(sessions, 3)). Criteria: 0.45 / sqrt(...). A
   workplace scale is observed only if the candidate took the workplace track (p = 0.5) and that scale came up
   (p = 0.75), with SE 0.5 / sqrt(min(answers, 2)).
3. Pairs. Each candidate is paired with 14 role tiers from the catalogue: 8 within one level of the candidate's
   observed level (the informative, hard cases) and 6 at random.
4. Label (from the TRUE values, which the model never sees): the tier fits when
       theta >= r                                   meets the tier's level
       min(fluency, vocabulary) >= r - 0.5          speaking-specific criteria not far below
       min(true key scales of the tier) >= r - 0.5  the role's workplace scales (lead: + meetings, putting a case)
       theta < r + 1.5                              not two levels above it (a more senior tier fits better)
   r = the tier's required level as a position (B2 = 4.0). The rule encodes the CEFR "can do" reading of a
   requirement; the learning task is to recover it from noisy, partly missing measurements.

Files (CSV, comma-separated, header row):
  candidates.csv  one row per candidate: true and observed values, sessions, split (train / valid / test)
  pairs.csv       one row per candidate x role tier: the model features (job_fit.FEATURES), label, split

Run from "Linguify new":
  linguify-portal-svc-main\\.venv\\Scripts\\python.exe ml\\job_matching\\generate_dataset.py [--candidates 5000]
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "linguify-portal-svc-main"))
from app.services import job_fit  # noqa: E402  (the same feature function as in serving)

SCALES = ["interview", "experience", "putting_a_case", "meetings", "cooperation", "information_exchange"]
CRIT = ["fluency_coherence", "lexical_resource", "grammar"]
SEED = 42
PARAMS = {"theta_mean": 3.8, "theta_sd": 0.9, "theta_min": 1.5, "theta_max": 6.4, "criterion_sd": 0.35,
          "scale_sd": 0.45, "se_overall": 0.35, "se_criterion": 0.45, "se_scale": 0.5, "p_workplace": 0.5,
          "p_scale_seen": 0.75, "pairs_near": 8, "pairs_random": 6, "split": [0.7, 0.15, 0.15]}


def true_fit(c, tier):
    r = job_fit.level_value(tier["level"])
    theta = c["theta"]
    speak = min(c["true_crit"]["fluency_coherence"], c["true_crit"]["lexical_resource"])
    scales = min(c["true_scales"][k] for k in tier["scales"])
    return int(theta >= r and speak >= r - 0.5 and scales >= r - 0.5 and theta < r + 1.5)


def simulate(n, rng, params=PARAMS):
    out = []
    for i in range(n):
        theta = float(np.clip(rng.normal(params["theta_mean"], params["theta_sd"]), params["theta_min"], params["theta_max"]))
        sessions = int(rng.choice([1, 2, 3, 4, 5, 6, 8], p=[0.25, 0.2, 0.18, 0.12, 0.1, 0.08, 0.07]))
        k = min(sessions, 3)
        true_crit = {c: theta + rng.normal(0, params["criterion_sd"]) for c in CRIT}
        true_scales = {s: theta + rng.normal(0, params["scale_sd"]) for s in SCALES}
        workplace = rng.random() < params["p_workplace"]
        obs_scales = {}
        if workplace:
            for s in SCALES:
                if rng.random() < params["p_scale_seen"]:
                    answers = int(rng.integers(1, 5))
                    obs_scales[s] = true_scales[s] + rng.normal(0, params["se_scale"] / np.sqrt(min(answers, 2)))
        out.append({"id": i, "theta": theta, "sessions": sessions, "true_crit": true_crit, "true_scales": true_scales,
                    "profile": {"overall": theta + rng.normal(0, params["se_overall"] / np.sqrt(k)),
                                "criteria": {c: v + rng.normal(0, params["se_criterion"] / np.sqrt(k))
                                             for c, v in true_crit.items()},
                                "scales": obs_scales, "sessions": sessions}})
    return out


def pairs_for(c, tiers, rng, params=PARAMS):
    near = [t for t in tiers if abs(job_fit.level_value(t[1]["level"]) - round(c["profile"]["overall"])) <= 1]
    pick = list(rng.choice(len(near), size=min(params["pairs_near"], len(near)), replace=False)) if near else []
    chosen = [near[j] for j in pick]
    rest = rng.choice(len(tiers), size=params["pairs_random"], replace=False)
    chosen += [tiers[j] for j in rest]
    return chosen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", type=int, default=5000)
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)
    cat = job_fit.catalogue()
    tiers = [(r, t) for r in cat["roles"] for t in r["tiers"]]
    cands = simulate(args.candidates, rng)
    order = rng.permutation(len(cands))
    a, b = int(PARAMS["split"][0] * len(cands)), int((PARAMS["split"][0] + PARAMS["split"][1]) * len(cands))
    split = {int(i): ("train" if j < a else "valid" if j < b else "test") for j, i in enumerate(order)}

    data_dir = os.path.join(HERE, "data")
    os.makedirs(data_dir, exist_ok=True)
    with open(os.path.join(data_dir, "candidates.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["candidate", "split", "sessions", "theta"] + [f"true_{c}" for c in CRIT] + [f"true_{s}" for s in SCALES]
                   + ["obs_overall"] + [f"obs_{c}" for c in CRIT] + [f"obs_{s}" for s in SCALES])
        for c in cands:
            p = c["profile"]
            w.writerow([c["id"], split[c["id"]], c["sessions"], round(c["theta"], 4)]
                       + [round(c["true_crit"][k], 4) for k in CRIT] + [round(c["true_scales"][s], 4) for s in SCALES]
                       + [round(p["overall"], 4)] + [round(p["criteria"][k], 4) for k in CRIT]
                       + [round(p["scales"][s], 4) if s in p["scales"] else "" for s in SCALES])
    n_pairs = pos = 0
    with open(os.path.join(data_dir, "pairs.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["candidate", "split", "role", "tier", "required_level"] + job_fit.FEATURES + ["label"])
        for c in cands:
            for role, tier in pairs_for(c, tiers, rng):
                y = true_fit(c, tier)
                w.writerow([c["id"], split[c["id"]], role["id"], tier["id"], tier["level"]]
                           + [round(v, 4) for v in job_fit.features(c["profile"], tier)] + [y])
                n_pairs += 1
                pos += y
    meta = {"seed": args.seed, "candidates": len(cands), "pairs": n_pairs, "positive_share": round(pos / n_pairs, 3),
            "params": PARAMS, "catalogue": cat.get("version"), "role_tiers": len(tiers),
            "splits": {s: sum(1 for v in split.values() if v == s) for s in ("train", "valid", "test")}}
    with open(os.path.join(data_dir, "dataset_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
