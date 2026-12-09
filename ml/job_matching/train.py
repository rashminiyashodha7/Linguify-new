"""Train and evaluate the role-fit model; save the model, the metrics and the training environment.

Inputs   ml/job_matching/data/pairs.csv, candidates.csv (generate_dataset.py), data/jobs/sl_professional_roles.json
Outputs  linguify-portal-svc-main/app/ml_models/job_fit_model.joblib   the deployed model (+ threshold, metadata)
         ml/job_matching/reports/metrics.json      every number in README.md / report.html
         ml/job_matching/reports/environment.json  Python, library versions, OS, CPU, seed, time, data hashes
         ml/job_matching/reports/curves.json       ROC, precision-recall and calibration points for the report

Protocol (no information from the test set is used before the final evaluation):
  - candidates are split 70 / 15 / 15 into train / validation / test (all pairs of a candidate stay together);
  - 5-fold GroupKFold cross-validation on the training candidates compares the algorithms (F1, ROC-AUC);
  - the decision threshold is the one with the best F1 on the validation candidates;
  - the chosen model is evaluated once on the test candidates: accuracy, precision, recall, F1, ROC-AUC, PR-AUC,
    Brier score, expected calibration error, confusion matrix, F1 by tier and by candidate level;
  - ranking on the test candidates with the SERVING code (job_fit.top_roles): precision@3 and hit@3 against the
    true labels of all 224 role tiers, and diversity / personalisation compared with the old level-only model;
  - robustness: the test is repeated on new candidates whose measurement error is 1.5 times larger.

Run from "Linguify new":
  linguify-portal-svc-main\\.venv\\Scripts\\python.exe ml\\job_matching\\train.py
"""
import csv
import datetime
import hashlib
import json
import os
import pickle
import platform
import sys
import time
import warnings
from collections import defaultdict
from itertools import combinations

import numpy as np
import sklearn
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, brier_score_loss, confusion_matrix, f1_score,
                             precision_recall_curve, precision_score, recall_score, roc_auc_score, roc_curve)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import joblib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PORTAL = os.path.join(ROOT, "linguify-portal-svc-main")
sys.path.insert(0, PORTAL)
sys.path.insert(0, HERE)
from app.services import job_fit  # noqa: E402
import generate_dataset as gen  # noqa: E402

SEED = 42
VERSION = "job-fit-2026.12"
MODEL_OUT = os.path.join(PORTAL, "app", "ml_models", "job_fit_model.joblib")
REPORTS = os.path.join(HERE, "reports")
LEVELS = job_fit.LEVELS


def load_pairs():
    with open(os.path.join(HERE, "data", "pairs.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    X = np.array([[float(r[k]) for k in job_fit.FEATURES] for r in rows])
    y = np.array([int(r["label"]) for r in rows])
    groups = np.array([int(r["candidate"]) for r in rows])
    split = np.array([r["split"] for r in rows])
    meta = [(r["tier"], r["required_level"]) for r in rows]
    return X, y, groups, split, meta


def load_candidates():
    with open(os.path.join(HERE, "data", "candidates.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        if r["split"] != "test":
            continue
        out.append({"id": int(r["candidate"]), "theta": float(r["theta"]), "sessions": int(r["sessions"]),
                    "true_crit": {c: float(r[f"true_{c}"]) for c in gen.CRIT},
                    "true_scales": {s: float(r[f"true_{s}"]) for s in gen.SCALES},
                    "profile": {"overall": float(r["obs_overall"]), "sessions": int(r["sessions"]),
                                "criteria": {c: float(r[f"obs_{c}"]) for c in gen.CRIT},
                                "scales": {s: float(r[f"obs_{s}"]) for s in gen.SCALES if r[f"obs_{s}"] != ""}}})
    return out


def ece(y, p, bins=10):
    edges = np.linspace(0, 1, bins + 1)
    total, err, points = len(y), 0.0, []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (p >= a) & (p < b if b < 1 else p <= b)
        if m.sum():
            err += m.sum() / total * abs(p[m].mean() - y[m].mean())
            points.append({"bin": [round(a, 2), round(b, 2)], "predicted": round(float(p[m].mean()), 4),
                           "observed": round(float(y[m].mean()), 4), "n": int(m.sum())})
    return round(float(err), 4), points


def scores(y, p, thr):
    pred = (p >= thr).astype(int)
    e, _ = ece(y, p)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"accuracy": round(accuracy_score(y, pred), 4), "precision": round(precision_score(y, pred, zero_division=0), 4),
            "recall": round(recall_score(y, pred, zero_division=0), 4), "f1": round(f1_score(y, pred, zero_division=0), 4),
            "roc_auc": round(roc_auc_score(y, p), 4) if len(set(y)) > 1 else None,
            "pr_auc": round(average_precision_score(y, p), 4), "brier": round(brier_score_loss(y, p), 4), "ece": e,
            "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}, "n": int(len(y)),
            "positives": int(y.sum())}


def best_threshold(y, p):
    best = (0.5, -1)
    for t in np.arange(0.2, 0.81, 0.01):
        f = f1_score(y, (p >= t).astype(int), zero_division=0)
        if f > best[1]:
            best = (round(float(t), 2), f)
    return best[0]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def old_model_top3(level):
    """The previous recruiter model: logistic regression on the CEFR level only, over 34 IT occupations."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = pickle.load(open(os.path.join(PORTAL, "app", "ml_models", "cefr_job_model_extended.pkl"), "rb"))
            enc = pickle.load(open(os.path.join(PORTAL, "app", "ml_models", "cefr_encoder_extended.pkl"), "rb"))
            if level not in list(enc.categories_[0]):
                return None
            probs = model.predict_proba(enc.transform([[level]]))[0]
        return tuple(str(model.classes_[i]) for i in np.argsort(probs)[::-1][:3])
    except Exception as e:  # noqa: BLE001
        print("old model not available:", e)
        return None


def ranking_eval(cands, tiers, label):
    """Recommendation quality of the serving code on test candidates."""
    p3, hit3, hit3_any, lists, by_level = [], [], [], [], defaultdict(list)
    for c in cands:
        top = job_fit.top_roles(c["profile"], None, 3)
        rel = [gen.true_fit(c, next(t for r, t in tiers if r["id"] == x["role"] and t["id"] == x["tier"])) for x in top]
        p3.append(sum(rel) / 3)
        hit3.append(int(any(rel)))
        if any(gen.true_fit(c, t) for _, t in tiers):
            hit3_any.append(int(any(rel)))
        key = tuple(sorted(x["role"] for x in top))
        lists.append(key)
        lvl = LEVELS[min(5, max(0, int(c["profile"]["overall"]) - 1))]
        by_level[lvl].append(key)
    return {"model": label, "precision_at_3": round(float(np.mean(p3)), 4), "hit_at_3": round(float(np.mean(hit3)), 4),
            "candidates_with_a_fitting_role": len(hit3_any),
            "hit_at_3_when_a_role_fits": round(float(np.mean(hit3_any)), 4) if hit3_any else None,
            "distinct_top3_lists": len(set(lists)), "candidates": len(cands),
            "roles_ever_suggested": len({r for k in lists for r in k}), "roles_in_catalogue": len({r["id"] for r, _ in tiers}),
            "same_level_jaccard": same_level_jaccard(by_level)}


def same_level_jaccard(by_level):
    """Mean Jaccard similarity of the top-3 lists of two candidates at the same CEFR level (1.0 = everyone at a
    level gets the same three roles, i.e. no personalisation)."""
    out = {}
    for lvl, lists in sorted(by_level.items()):
        sims = [len(set(a) & set(b)) / len(set(a) | set(b)) for a, b in combinations(lists[:120], 2)]
        if sims:
            out[lvl] = round(float(np.mean(sims)), 3)
    return out


def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    X, y, groups, split, meta = load_pairs()
    tr, va, te = split == "train", split == "valid", split == "test"
    print(f"pairs: train {tr.sum()}, valid {va.sum()}, test {te.sum()}; positive share {y.mean():.3f}")

    candidates = {
        "logistic_regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0)),
        "random_forest": RandomForestClassifier(n_estimators=300, min_samples_leaf=5, n_jobs=-1, random_state=SEED),
        "gradient_boosting": HistGradientBoostingClassifier(max_iter=400, learning_rate=0.06, max_leaf_nodes=31,
                                                            l2_regularization=1.0, early_stopping=True,
                                                            validation_fraction=0.1, random_state=SEED),
    }
    # 1. cross-validation on the training candidates
    cv = {}
    gkf = GroupKFold(n_splits=5)
    Xtr, ytr, gtr = X[tr], y[tr], groups[tr]
    for name, est in candidates.items():
        f1s, aucs = [], []
        for a, b in gkf.split(Xtr, ytr, gtr):
            m = clone(est).fit(Xtr[a], ytr[a])
            p = m.predict_proba(Xtr[b])[:, 1]
            f1s.append(f1_score(ytr[b], (p >= 0.5).astype(int)))
            aucs.append(roc_auc_score(ytr[b], p))
        cv[name] = {"f1_mean": round(float(np.mean(f1s)), 4), "f1_sd": round(float(np.std(f1s)), 4),
                    "roc_auc_mean": round(float(np.mean(aucs)), 4), "roc_auc_sd": round(float(np.std(aucs)), 4)}
        print(f"CV {name}: F1 {cv[name]['f1_mean']} +/- {cv[name]['f1_sd']}, AUC {cv[name]['roc_auc_mean']}")
    best = max(cv, key=lambda k: cv[k]["roc_auc_mean"])
    # one-standard-error rule: models within one SD of the best CV AUC are treated as equivalent, and the smallest
    # of them (deployed file size) is chosen
    equivalent = [k for k in cv if cv[k]["roc_auc_mean"] >= cv[best]["roc_auc_mean"] - cv[best]["roc_auc_sd"]]

    # 2. fit every model on train, threshold on validation, evaluate on test
    results, fitted = {}, {}
    for name, est in candidates.items():
        m = clone(est).fit(X[tr], y[tr])
        thr = best_threshold(y[va], m.predict_proba(X[va])[:, 1])
        results[name] = {"threshold": thr, **scores(y[te], m.predict_proba(X[te])[:, 1], thr)}
        fitted[name] = (m, thr)
        results[name]["model_bytes"] = len(pickle.dumps(m))
    chosen = min(equivalent, key=lambda k: results[k]["model_bytes"])
    print(f"equivalent by CV AUC: {equivalent}; chosen (smallest): {chosen}")
    # baselines
    gap = X[:, job_fit.FEATURES.index("gap_overall")]
    rule_p = ((gap >= 0) & (gap < 1.5)).astype(float)
    results["rule_baseline"] = {"threshold": 0.5, **scores(y[te], rule_p[te], 0.5),
                                "description": "measured overall level meets the tier and is < 2 levels above it"}
    lvl_cols = [job_fit.FEATURES.index("gap_overall"), job_fit.FEATURES.index("required")]
    lvl_model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(X[tr][:, lvl_cols], y[tr])
    thr_l = best_threshold(y[va], lvl_model.predict_proba(X[va][:, lvl_cols])[:, 1])
    results["level_only_model"] = {"threshold": thr_l, **scores(y[te], lvl_model.predict_proba(X[te][:, lvl_cols])[:, 1], thr_l),
                                   "description": "logistic regression on the overall level and the required level only "
                                                  "(the design of the old model)"}

    model, thr = fitted[chosen]
    p_te = model.predict_proba(X[te])[:, 1]
    # breakdowns
    by_tier, by_level = {}, {}
    tiers_te = np.array([m[0] for m in meta])[te]
    req_te = np.array([m[1] for m in meta])[te]
    for t in job_fit.TIER_INDEX:
        m = tiers_te == t
        by_tier[t] = {"f1": round(f1_score(y[te][m], (p_te[m] >= thr).astype(int), zero_division=0), 4), "n": int(m.sum())}
    for lv in LEVELS:
        m = req_te == lv
        if m.sum():
            by_level[lv] = {"f1": round(f1_score(y[te][m], (p_te[m] >= thr).astype(int), zero_division=0), 4),
                            "accuracy": round(accuracy_score(y[te][m], (p_te[m] >= thr).astype(int)), 4), "n": int(m.sum())}
    fpr, tpr, _ = roc_curve(y[te], p_te)
    prec, rec, _ = precision_recall_curve(y[te], p_te)
    _, calib = ece(y[te], p_te)
    idx = np.linspace(0, len(fpr) - 1, min(60, len(fpr))).astype(int)
    idx2 = np.linspace(0, len(prec) - 1, min(60, len(prec))).astype(int)
    curves = {"roc": [[round(float(fpr[i]), 4), round(float(tpr[i]), 4)] for i in idx],
              "pr": [[round(float(rec[i]), 4), round(float(prec[i]), 4)] for i in idx2], "calibration": calib}
    importance = None
    if hasattr(model, "feature_importances_"):
        importance = dict(zip(job_fit.FEATURES, [round(float(v), 4) for v in model.feature_importances_]))
    else:
        from sklearn.inspection import permutation_importance
        sub = rng.choice(np.where(te)[0], size=min(6000, te.sum()), replace=False)
        pi = permutation_importance(model, X[sub], y[sub], scoring="roc_auc", n_repeats=5, random_state=SEED)
        importance = dict(zip(job_fit.FEATURES, [round(float(v), 4) for v in pi.importances_mean]))

    # 3. save the model, then evaluate recommendations with the serving code
    bundle = {"model": model, "threshold": thr, "features": job_fit.FEATURES, "version": VERSION, "algorithm": chosen,
              "trained_at": datetime.datetime.utcnow().isoformat() + "Z", "catalogue": job_fit.catalogue().get("version"),
              "metrics": {k: results[chosen][k] for k in ("accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc", "brier", "ece")}}
    os.makedirs(os.path.dirname(MODEL_OUT), exist_ok=True)
    joblib.dump(bundle, MODEL_OUT)
    job_fit._model = bundle
    tiers = [(r, t) for r in job_fit.catalogue()["roles"] for t in r["tiers"]]
    test_c = load_candidates()
    ranking = {"new_model": ranking_eval(test_c, tiers, chosen)}
    job_fit._model = False
    ranking["rule_baseline"] = ranking_eval(test_c, tiers, "rule")
    job_fit._model = bundle
    # the old model on the same candidates (it only knows 34 IT occupations, so only diversity can be compared)
    old_lists, old_by_level = [], defaultdict(list)
    for c in test_c:
        lvl = LEVELS[min(5, max(0, int(c["profile"]["overall"]) - 1))]
        top = old_model_top3(lvl)
        if top:
            old_lists.append(tuple(sorted(top)))
            old_by_level[lvl].append(tuple(sorted(top)))
    ranking["old_model"] = {"model": "old level-only logistic regression (34 IT occupations)",
                            "candidates_with_output": len(old_lists), "distinct_top3_lists": len(set(old_lists)),
                            "occupations_ever_suggested": len({o for k in old_lists for o in k}),
                            "occupations_in_model": 34, "same_level_jaccard": same_level_jaccard(old_by_level)}

    # 4. robustness: new candidates with 1.5 x the measurement error
    params = dict(gen.PARAMS)
    for k in ("se_overall", "se_criterion", "se_scale"):
        params[k] *= 1.5
    noisy = gen.simulate(1500, np.random.default_rng(SEED + 1), params)
    Xn, yn = [], []
    for c in noisy:
        for r, t in gen.pairs_for(c, tiers, rng, params):
            Xn.append(job_fit.features(c["profile"], t))
            yn.append(gen.true_fit(c, t))
    Xn, yn = np.array(Xn), np.array(yn)
    gapn = Xn[:, job_fit.FEATURES.index("gap_overall")]
    robustness = {"measurement_error_factor": 1.5,
                  "new_model": scores(yn, model.predict_proba(Xn)[:, 1], thr),
                  "rule_baseline": scores(yn, ((gapn >= 0) & (gapn < 1.5)).astype(float), 0.5)}

    data_meta = json.load(open(os.path.join(HERE, "data", "dataset_meta.json"), encoding="utf-8"))
    metrics = {"version": VERSION, "chosen": chosen, "equivalent_by_cv": equivalent, "threshold": thr, "cross_validation": cv, "test": results,
               "by_tier": by_tier, "by_required_level": by_level, "feature_importance": importance,
               "ranking": ranking, "robustness": robustness, "dataset": data_meta}
    env = {"python": sys.version.split()[0], "platform": platform.platform(), "machine": platform.machine(),
           "processor": platform.processor(), "cpu_count": os.cpu_count(), "scikit_learn": sklearn.__version__,
           "numpy": np.__version__, "joblib": joblib.__version__, "seed": SEED,
           "trained_at": bundle["trained_at"], "training_seconds": round(time.time() - t0, 1),
           "data_sha256": {f: sha256(os.path.join(HERE, "data", f)) for f in ("pairs.csv", "candidates.csv")},
           "catalogue_sha256": sha256(job_fit.CATALOGUE_PATH), "model_sha256": sha256(MODEL_OUT),
           "model_file": os.path.relpath(MODEL_OUT, ROOT)}
    os.makedirs(REPORTS, exist_ok=True)
    json.dump(metrics, open(os.path.join(REPORTS, "metrics.json"), "w", encoding="utf-8"), indent=1)
    json.dump(env, open(os.path.join(REPORTS, "environment.json"), "w", encoding="utf-8"), indent=1)
    json.dump(curves, open(os.path.join(REPORTS, "curves.json"), "w", encoding="utf-8"))
    print(json.dumps({"chosen": chosen, "test": results[chosen], "ranking": ranking, "robustness": {
        k: {m: v[m] for m in ("f1", "roc_auc")} for k, v in robustness.items() if isinstance(v, dict)}}, indent=1))
    print(f"saved {MODEL_OUT} in {env['training_seconds']} s")


if __name__ == "__main__":
    main()
