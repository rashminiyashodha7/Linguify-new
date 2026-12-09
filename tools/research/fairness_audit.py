"""E5. Fairness audit of the English decisions and of the speech recogniser, by learner group.

Groups available without collecting new personal data: interface language (en / si / ta, a proxy for first
language; a stated limitation), learner category (university student, working professional) and country. A
consented survey can add other groups: --groups CSV with columns user_id, group.

Reported per group:
  - learners, sessions, mean general score;
  - selection rate: the share whose decision on a level (--level, default B2) is "meets"; and the ratio to the
    group with the highest rate. A ratio below 0.8 is flagged (the four-fifths rule of the US Uniform Guidelines
    on Employee Selection Procedures, 1978, a common first screen for adverse impact; it is not proof of bias,
    as groups may differ in ability, and needs a check with human ratings);
  - share borderline and below (the three-way decision with the SEM used by the portal);
  - speech recognition: mean word confidence and share of unsure words (audit.intelligibility), and, with
    --wer CSV (progress_id, human_transcript), the word error rate against human transcripts (Koenecke et al.,
    2020, found large ASR error gaps between speaker groups).
Groups with fewer than MIN_N learners are reported but marked provisional.

usage (from "Linguify new"; reads the shared database):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\research\\fairness_audit.py
      [--level B2] [--by ui_language role country] [--groups survey.csv] [--wer human.csv] [--csv out.csv]
"""
import argparse
import csv
import json
import math
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDENTITY = os.path.join(ROOT, "linguify-identity-svc--main")
sys.path.insert(0, IDENTITY)
os.chdir(IDENTITY)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(IDENTITY, ".env"))
from app import create_app  # noqa: E402
from app.models import db  # noqa: E402

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
CUTS = {"IELTS": [0, 3.0, 4.0, 5.5, 7.0, 8.5], "CEFR": [0, 20, 40, 55, 70, 85]}
SEM = {"IELTS": 0.5, "CEFR": 7.0}  # session SEM defaults (learning service measurement.py)
MIN_N = 30

ap = argparse.ArgumentParser()
ap.add_argument("--level", default="B2")
ap.add_argument("--by", nargs="+", default=["ui_language", "role", "country"])
ap.add_argument("--groups")
ap.add_argument("--wer")
ap.add_argument("--z", type=float, default=1.0)
ap.add_argument("--csv")
a = ap.parse_args()


def wer(ref, hyp):
    r, h = ref.lower().split(), hyp.lower().split()
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)] / max(1, len(r))


app = create_app()
with app.app_context():
    users = {r[0]: {"ui_language": r[1] or "not set", "role": r[2], "country": r[3] or "not given"}
             for r in db.session.execute(db.text(
                 "SELECT id, ui_language, role, country FROM users WHERE role IN "
                 "('University Student', 'Working Professional', 'School Student')"))}
    rows = db.session.execute(db.text(
        "SELECT id, user_id, session_id, score, reviewed_score, pathway, audit, transcript, timestamp "
        "FROM user_progress")).fetchall()

survey = {}
if a.groups:
    survey = {r["user_id"]: r["group"] for r in csv.DictReader(open(a.groups, encoding="utf-8-sig"))}
human = {}
if a.wer:
    human = {r["progress_id"]: r["human_transcript"] for r in csv.DictReader(open(a.wer, encoding="utf-8-sig"))}

per_user = defaultdict(lambda: defaultdict(list))
asr = defaultdict(list)
for pid, uid, sid, score, reviewed, pathway, audit, transcript, ts in rows:
    if uid not in users:
        continue
    audit = json.loads(audit) if isinstance(audit, str) else (audit or {})
    if (audit or {}).get("track") == "workplace":
        continue  # the general level, as in the level model
    per_user[uid][(sid, pathway)].append((ts, reviewed if reviewed is not None else score))
    intel = (audit or {}).get("intelligibility") or {}
    asr[uid].append({"conf": intel.get("mean_word_confidence"), "unsure": intel.get("unsure_word_share"),
                     "wer": wer(human[pid], transcript or "") if pid in human else None})


def decision(uid):
    sessions = sorted(((min(t for t, _ in v), sum(s for _, s in v) / len(v), p) for (sid, p), v in per_user[uid].items()))
    if not sessions:
        return None, None
    recent = sessions[-3:]
    pathway = "IELTS" if "IELTS" in str(recent[-1][2]).upper() else "CEFR"
    raw = sum(s for _, s, _ in recent) / len(recent)
    se = SEM[pathway] / math.sqrt(len(recent))
    cut = CUTS[pathway][LEVELS.index(a.level)]
    d = "meets" if raw - a.z * se >= cut else "below" if raw + a.z * se < cut else "borderline"
    return d, (raw, pathway, len(sessions))


out_rows = []
dims = list(a.by) + (["survey_group"] if survey else [])
for dim in dims:
    groups = defaultdict(list)
    for uid in per_user:
        g = survey.get(uid) if dim == "survey_group" else users[uid].get(dim)
        if g is not None:
            groups[g].append(uid)
    stats = {}
    for g, uids in groups.items():
        decs = [(decision(u), u) for u in uids]
        decs = [(d, info, u) for (d, info), u in decs if d]
        if not decs:
            continue
        n = len(decs)
        conf = [x["conf"] for u in uids for x in asr[u] if isinstance(x["conf"], (int, float))]
        unsure = [x["unsure"] for u in uids for x in asr[u] if isinstance(x["unsure"], (int, float))]
        wers = [x["wer"] for u in uids for x in asr[u] if x["wer"] is not None]
        stats[g] = {"learners": n, "sessions": sum(info[2] for _, info, _ in decs),
                    "meets": sum(d == "meets" for d, _, _ in decs) / n,
                    "borderline": sum(d == "borderline" for d, _, _ in decs) / n,
                    "below": sum(d == "below" for d, _, _ in decs) / n,
                    "asr_confidence": sum(conf) / len(conf) if conf else None,
                    "asr_unsure": sum(unsure) / len(unsure) if unsure else None,
                    "wer": sum(wers) / len(wers) if wers else None, "wer_n": len(wers)}
    if not stats:
        continue
    top = max(s["meets"] for s in stats.values()) or None
    print(f"== by {dim} (decision on CEFR {a.level}, z = {a.z})")
    print(f"   {'group':<22} {'n':>5} {'meets':>7} {'ratio':>7} {'border':>7} {'below':>7} {'ASR conf':>9} {'unsure':>7} {'WER':>9}")
    for g, s in sorted(stats.items(), key=lambda kv: -kv[1]["learners"]):
        ratio = s["meets"] / top if top else None
        flag = " <0.8" if ratio is not None and ratio < 0.8 else ""
        prov = " (provisional)" if s["learners"] < MIN_N else ""
        f = lambda v, p=2: "-" if v is None else f"{v:.{p}f}"  # noqa: E731
        wer_txt = "-" if s["wer"] is None else "%.3f n=%d" % (s["wer"], s["wer_n"])
        print(f"   {str(g)[:22]:<22} {s['learners']:>5} {s['meets']:>7.0%} {f(ratio):>7}{flag:<5}{s['borderline']:>5.0%} "
              f"{s['below']:>7.0%} {f(s['asr_confidence'], 3):>9} {f(s['asr_unsure'], 3):>7} "
              f"{wer_txt:>9}{prov}")
        out_rows.append({"dimension": dim, "group": g, **{k: (round(v, 4) if isinstance(v, float) else v)
                                                          for k, v in s.items()}, "ratio_to_top": ratio})
    print()
print("Reading: a ratio below 0.8 calls for a check, not a conclusion: compare with human ratings of the same "
      "answers (agreement.py) and with the ASR error gap (WER) before attributing it to the system.")
if a.csv and out_rows:
    with open(a.csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out_rows[0]))
        w.writeheader()
        w.writerows(out_rows)
    print(f"written {a.csv}")
