"""Scores a folder of recorded answers with the Linguify pipeline in four variants, for the validation and
ablation study (thesis Chapter 8). Nothing is stored in the databases.

  A  transcript only            (LLM judge with no descriptors, metrics or syntax analysis)
  B  + official descriptors
  C  + rule-based metrics
  D  full pipeline              (+ syntax agent, short-answer cap, 3 runs with median)

Input CSV (UTF-8) columns: file, part (part_1/part_2/part_3), pathway (IELTS/CEFR), question
  file is relative to the CSV's folder. Extra columns (e.g. learner group) are copied to the output.
Output CSV: one row per recording with the transcript, metrics and the score of every variant.

usage (from "Linguify new"):
  linguify-assessment-svc-main\\.venv\\Scripts\\python.exe tools\\research\\score_recordings.py recordings.csv scores.csv
  [--variants A,B,C,D] [--whisper base]
"""
import argparse
import csv
import json
import os
os.environ.setdefault("LLM_USAGE_TAG", "research")  # keep research calls out of the production cost report
import sys

SVC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-assessment-svc-main")
sys.path.insert(0, os.path.abspath(SVC))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(SVC, ".env"))
ap = argparse.ArgumentParser()
ap.add_argument("recordings")
ap.add_argument("out")
ap.add_argument("--variants", default="A,B,C,D")
ap.add_argument("--whisper", default=os.getenv("WHISPER_MODEL", "base"))
args = ap.parse_args()
os.environ["WHISPER_MODEL"] = args.whisper

import google.generativeai as genai  # noqa: E402

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
from app.services.transcription_service import TranscriptionService, intelligibility_indicator  # noqa: E402
from app.services.syntax_agent import SyntaxAgent  # noqa: E402
from app.services.assessor_agent import AssessorAgent  # noqa: E402
from app.services import rule_metrics  # noqa: E402

VARIANTS = {
    "A": ({"descriptors": False, "metrics": False, "syntax": False}, 1, False),
    "B": ({"descriptors": True, "metrics": False, "syntax": False}, 1, False),
    "C": ({"descriptors": True, "metrics": True, "syntax": False}, 1, False),
    "D": ({"descriptors": True, "metrics": True, "syntax": True}, 3, True),
}
chosen = [v.strip() for v in args.variants.split(",") if v.strip() in VARIANTS]
base = os.path.dirname(os.path.abspath(args.recordings))
asr, syntax, assessor = TranscriptionService(), SyntaxAgent(), AssessorAgent()
rows = list(csv.DictReader(open(args.recordings, encoding="utf-8-sig")))
out_rows = []
for i, row in enumerate(rows, 1):
    heard = asr.transcribe_detailed(os.path.join(base, row["file"]))
    metrics = rule_metrics.compute(heard["text"], heard["words"], row["part"])
    report = syntax.analyze(heard["text"]) if "D" in chosen else ""
    result = dict(row, transcript=heard["text"], asr_model=heard["asr_model"], metrics=json.dumps(metrics),
                  intelligibility=json.dumps(intelligibility_indicator(heard["words"])))
    for v in chosen:
        options, runs, cap = VARIANTS[v]
        r = assessor.synthesize(report if options["syntax"] else "", row["pathway"], "study", "study",
                                transcript=heard["text"], question=row["question"],
                                metrics=metrics if options["metrics"] else None, part=row["part"],
                                score_cap=rule_metrics.score_cap(metrics, row["pathway"]) if cap else None,
                                options=options, runs=runs, sync=False)
        result[f"score_{v}"] = r.get("score")
        for c in ("fluency_coherence", "lexical_resource", "grammar"):
            result[f"{c}_{v}"] = (r.get("criteria") or {}).get(c)
        if v == "D":
            result["spread_D"] = (r.get("uncertainty") or {}).get("spread")
            result["flags_D"] = ";".join(r.get("flags", []))
    out_rows.append(result)
    print(f"{i}/{len(rows)} {row['file']}: " + ", ".join(f"{v}={result.get(f'score_{v}')}" for v in chosen), flush=True)

with open(args.out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()) if out_rows else ["file"])
    w.writeheader()
    w.writerows(out_rows)
print("written", args.out)
