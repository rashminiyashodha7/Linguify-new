# Role-fit model: model card and training evidence

This folder holds everything behind the job suggestions in Linguify: the role catalogue, the dataset, the training
code, the trained model and the results. To read the results, open `reports/report.html` in a browser. It works
offline, has charts, and gives every number in a table.

| What a reviewer may ask for | Where it is |
|---|---|
| The dataset | `data/pairs.csv` (69,752 rows), `data/candidates.csv` (5,000 rows), `data/dataset_meta.json` |
| How the dataset was made | `generate_dataset.py` (all assumptions are at the top of the file) and the "Dataset" section below |
| The job roles and their levels | `../../data/jobs/sl_professional_roles.json`, built by `build_catalogue.py` |
| The training environment | `reports/environment.json`: Python, library versions, OS, CPU, seed, SHA-256 of the data and model |
| Accuracy, F1, ROC-AUC, confusion matrix | `reports/metrics.json` and `reports/report.html` |
| The deployed model | `linguify-portal-svc-main/app/ml_models/job_fit_model.joblib` (1.4 MB) |
| The code that uses the model in the app | `linguify-portal-svc-main/app/services/job_fit.py` (also used by the training code) |

## 1. Purpose

Given a learner's **measured spoken English**, the model suggests **English-intensive professional roles in Sri
Lanka** and the **seniority** their English fits now (trainee, associate, senior, lead).
- **Learners** see which roles fit now, the next step up, and the gap to the role they want. The suggestions are
  recalculated from the learner's current level every time the page opens, so they change as the learner improves.
- **Recruiters** see the three roles that fit a candidate best. These are indicative only, never a hiring decision.

**Out of scope.** Degrees, technical skills, work experience and personality are not inputs. The model judges only
whether the candidate's spoken English is at the level a role needs.

## 2. Why the old model was replaced

The old model was `cefr_job_model_extended.pkl`: a logistic regression over 34 IT occupations with a single input,
the CEFR level. Because the level was its only input, **every candidate at the same level received the same top
three jobs** (always roles such as software developer). The learner list had a different problem. It offered all
894 O*NET occupations, including plumbing and clerical work, where spoken English is rarely what decides hiring in
Sri Lanka.

## 3. Role catalogue (`build_catalogue.py`)

- **Coverage.** 56 roles in 13 categories: Software & IT; Business Analysis & Data; Project & Product Management;
  Banking & Finance; Marketing, Sales & Customer Success; BPO/KPO & CX; HR & Training; Education; Hospitality &
  Tourism; Healthcare; Law & Compliance; Media & Communications; Aviation & Logistics.
- **Base level.** Each role is anchored to one O*NET 30.2 occupation. The occupation's Oral Communication Demand
  Index (OCDI, thesis Eq. 3.7) sets the associate level: OCDI below 53 gives **B1**, 53 to 59 gives **B2**, and 59
  or above gives **C1**.
- **Sri Lankan adjustments.** Nine roles have their level adjusted for the Sri Lankan labour market. Each adjustment
  has a written reason in the file. One example: voice customer experience (CX) for overseas clients is set to B2,
  because Sri Lankan BPOs test spoken English at hiring.
- **Seniority tiers.** Trainee is one level below the base, associate is the base, and senior is one level above.
  Lead / manager is also one level above, and additionally requires the *meetings* and *putting a case* scales.
  The floor is B1. The ceiling is C1, or C2 for roles whose work is spoken English itself (law, lecturing,
  presenting, interpreting, English teaching).
  - Example: Trainee Business Analyst **B1** → Business Analyst **B2** → Senior BA **C1** → Lead BA **C1**, plus
    leadership scales.

## 4. Dataset (`generate_dataset.py`)

**Why the data is simulated.** No public data exists on hiring outcomes and spoken-English levels for these roles
in Sri Lanka, and Linguify's own learners are too few to train on. The dataset is therefore **simulated, with every
assumption written down**:

1. **Candidates (5,000).**
   - Each has a true overall level θ drawn from N(3.8, 0.9) on a scale where A1 = 1 and C2 = 6, so most candidates
     are B1 to B2.
   - Fluency, vocabulary and grammar each equal θ ± 0.35 (standard deviation).
   - The six CEFR workplace scales each equal θ ± 0.45 (standard deviation).
2. **Measurement: what Linguify sees.**
   - Each session's score has a standard error of 0.35 level units, about half an IELTS band.
   - Linguify averages the last three sessions.
   - A workplace scale is observed only if the candidate took the workplace track (p = 0.5) and the scale came up
     (p = 0.75).
3. **Pairs (69,752).** Each candidate is paired with 14 role tiers: 8 within one level of the candidate and 6 at
   random.
4. **Label.** A tier *fits* when, using the true values that the model never sees, all four hold:
   - θ ≥ required level;
   - fluency and vocabulary ≥ required − 0.5;
   - the role's key workplace scales ≥ required − 0.5;
   - θ < required + 1.5 (not over-qualified by two levels).

   26% of pairs fit.
5. **Split by candidate:** 70% train, 15% validation, 15% test. All pairs of one candidate stay in one split, so the
   model is always tested on people it has never seen.

**What the model learns.** It learns to recover the true fit from noisy, partly missing measurements. Its value
over the plain rule is that it weighs the criteria and workplace scales and accounts for measurement error and
missing evidence. It also gives a probability rather than a yes/no.

## 5. Training (`train.py`)

| Item | Detail |
|---|---|
| Algorithms compared | Logistic regression, random forest, gradient boosting (scikit-learn `HistGradientBoostingClassifier`) |
| Baselines | The transparent level rule, and a level-only logistic regression (the old design) |
| Model selection | 5-fold GroupKFold cross-validation on the training candidates. Models within one SD of the best CV AUC count as equal, and the smallest file is chosen (one-standard-error rule) |
| Decision threshold | Highest F1 on the validation candidates (0.40) |
| Deployed model | Gradient boosting, 1.4 MB. The random forest was equally accurate but 39 MB |
| Inputs (11 features) | For each criterion and workplace scale, the gap between the candidate's level and the tier's level; how many of the role's scales are unmeasured; number of sessions; tier; required level |
| Environment | Python 3.10.11, scikit-learn 1.6.1, NumPy 2.2.6, Windows 10, Intel 8-core CPU, seed 42, about 104 s |

## 6. Results on the held-out test candidates (750 candidates, 10,460 pairs)

| Model | Accuracy | Precision | Recall | **F1** | **ROC-AUC** | PR-AUC | Brier | ECE |
|---|---|---|---|---|---|---|---|---|
| **Gradient boosting (deployed)** | 0.936 | 0.853 | 0.912 | **0.882** | **0.980** | 0.940 | 0.048 | 0.022 |
| Random forest | 0.936 | 0.851 | 0.917 | 0.883 | 0.981 | 0.947 | 0.045 | 0.008 |
| Logistic regression | 0.926 | 0.823 | 0.914 | 0.866 | 0.957 | 0.756 | 0.075 | 0.100 |
| Rule baseline | 0.916 | 0.800 | 0.912 | 0.852 | 0.915 | 0.753 | 0.084 | 0.084 |
| Level-only model (old design) | 0.906 | 0.782 | 0.892 | 0.833 | 0.945 | 0.733 | 0.083 | 0.085 |

**Other test results**
- **Cross-validation:** gradient boosting F1 0.880 ± 0.005, ROC-AUC 0.983 ± 0.002.
- **Confusion matrix:** TP 2,520, FN 242, FP 433, TN 7,265.
- **Calibration:** expected calibration error (ECE) is 0.022, so a "70% fit" can be read at face value.

**Recommendations, measured with the app's own serving code (`job_fit.top_roles`)**

| | New model | Rule baseline | Old model |
|---|---|---|---|
| Top 3 contains a role that truly fits (candidates with any fitting role) | **96.2%** | 84.6% | n/a |
| Different top-3 lists across 750 candidates | **106** | 3 | 2 |
| Roles ever suggested | 42 of 56 | 7 of 56 | 6 of 34 |
| Similarity of two same-level candidates' lists (Jaccard; 1.0 = identical) | B1 0.35, B2 0.30, C1 0.20 | 1.0 | 1.0 |

**Robustness.** On new candidates whose measurement error is 1.5 times larger than in training, the model keeps
F1 0.841 and AUC 0.971. The rule drops to F1 0.791 and AUC 0.869.

## 7. Limitations (say these before you are asked)

- The labels encode the CEFR reading of a requirement, not real hiring outcomes. The high scores show that the
  model recovers that definition from noisy evidence; they do not show that it predicts who gets hired.
- **Validation plan:**
  - collect consenting learners' job outcomes, and recruiters' "suitable / not suitable" decisions recorded in the
    recruiter hub;
  - re-train on the real decisions;
  - report the same metrics.
- The role levels come from O*NET, which describes US jobs, with documented Sri Lankan adjustments. They should be
  checked with Sri Lankan employers or HR panels.
- The model uses no demographic data, so no protected attribute can drive a suggestion. Performance by required
  level and by tier is reported (`metrics.json`: `by_required_level`, `by_tier`).
- Below B1, no professional tier fits by design. Those learners see the next goal instead.

## 8. Reproduce

From "Linguify new", using the portal's virtual environment:

```
linguify-portal-svc-main\.venv\Scripts\python.exe ml\job_matching\build_catalogue.py
linguify-portal-svc-main\.venv\Scripts\python.exe ml\job_matching\generate_dataset.py
linguify-portal-svc-main\.venv\Scripts\python.exe ml\job_matching\train.py
linguify-portal-svc-main\.venv\Scripts\python.exe ml\job_matching\report.py
```

With the same seed you get the same dataset and model. The SHA-256 hashes in `reports/environment.json` identify
the exact files.
