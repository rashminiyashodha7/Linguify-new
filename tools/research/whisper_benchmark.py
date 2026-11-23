"""Speech-recognition accuracy on Sri Lankan learners: word error rate (WER) and time per answer for several
Whisper sizes, overall and per learner group (e.g. Sinhala-L1 / Tamil-L1), and whether fillers survive.

Input CSV columns: file, reference (a careful human transcript, with fillers such as "um" written out),
optional group. file is relative to the CSV's folder.

usage: linguify-assessment-svc-main\\.venv\\Scripts\\python.exe tools\\research\\whisper_benchmark.py refs.csv
       [--models base,small] [--group l1]
"""
import argparse
import csv
import os
import re
import sys
import time

SVC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-assessment-svc-main")
sys.path.insert(0, os.path.abspath(SVC))
import whisper  # noqa: E402
from app.services.transcription_service import FILLER_PROMPT  # noqa: E402

FILLERS = {"um", "umm", "uh", "uhh", "er", "erm", "ah", "hmm", "mm"}


def words(t):
    return re.findall(r"[a-z']+", t.lower())


def wer(ref, hyp):
    r, h = words(ref), words(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)] / max(1, len(r)), len(r)


ap = argparse.ArgumentParser()
ap.add_argument("csv")
ap.add_argument("--models", default="base,small")
ap.add_argument("--group")
a = ap.parse_args()
base = os.path.dirname(os.path.abspath(a.csv))
rows = list(csv.DictReader(open(a.csv, encoding="utf-8-sig")))
for name in a.models.split(","):
    model = whisper.load_model(name)
    errors, total, secs, kept, ref_fill, by_group = 0.0, 0, 0.0, 0, 0, {}
    for r in rows:
        t = time.time()
        hyp = model.transcribe(os.path.join(base, r["file"]), fp16=False, language="en", temperature=0.0,
                               condition_on_previous_text=False, initial_prompt=FILLER_PROMPT)["text"]
        secs += time.time() - t
        e, n = wer(r["reference"], hyp)
        errors += e * n
        total += n
        rf = sum(w in FILLERS for w in words(r["reference"]))
        ref_fill += rf
        kept += min(rf, sum(w in FILLERS for w in words(hyp)))
        g = by_group.setdefault(r.get(a.group, "all") if a.group else "all", [0.0, 0])
        g[0] += e * n
        g[1] += n
    print(f"whisper-{name}: WER {errors / max(1, total):.1%} over {total} words, "
          f"{secs / max(1, len(rows)):.1f} s per answer, fillers kept {kept}/{ref_fill}")
    if a.group:
        for g, (e, n) in sorted(by_group.items()):
            print(f"   {a.group}={g}: WER {e / max(1, n):.1%} ({n} words)")
