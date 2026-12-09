"""Speech-recognition accuracy on Sri Lankan learners: word error rate (WER) and time per answer for several
Whisper sizes and prompts, overall and per learner group (e.g. Sinhala-L1 / Tamil-L1), whether fillers
survive, and whether Whisper's "unsure" words really are the misrecognised ones.

The last measure validates the coaching display: a correction over a word with confidence below
LOW_CONFIDENCE is shown as "possibly misheard" rather than as the learner's error. Reported:
  unsure precision  of the words Whisper was unsure of, the share that were really wrong
  unsure recall     of the wrongly recognised words, the share Whisper was unsure of

Input CSV columns: file, reference (a careful human transcript, with fillers such as "um" written out),
optional question (the task wording, for --prompts context) and a group column. file is relative to the
CSV's folder.

usage: linguify-assessment-svc-main\\.venv\\Scripts\\python.exe tools\\research\\whisper_benchmark.py refs.csv
       [--models base,small] [--prompts filler,context] [--group l1]
"""
import argparse
import csv
import difflib
import os
import re
import sys
import time

SVC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-assessment-svc-main")
sys.path.insert(0, os.path.abspath(SVC))
import whisper  # noqa: E402
from app.services.transcription_service import build_prompt, LOW_CONFIDENCE  # noqa: E402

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


def wrong_hyp_words(ref, hyp_tokens):
    """Indices of recognised words that do not match the reference (substitutions and insertions)."""
    sm = difflib.SequenceMatcher(None, words(ref), hyp_tokens, autojunk=False)
    ok = set()
    for a, b, size in sm.get_matching_blocks():
        ok.update(range(b, b + size))
    return {j for j in range(len(hyp_tokens)) if j not in ok}


ap = argparse.ArgumentParser()
ap.add_argument("csv")
ap.add_argument("--models", default="base,small")
ap.add_argument("--prompts", default="filler", help="filler (production default) and/or context (question)")
ap.add_argument("--group")
a = ap.parse_args()
base = os.path.dirname(os.path.abspath(a.csv))
rows = list(csv.DictReader(open(a.csv, encoding="utf-8-sig")))
print(f"{len(rows)} recordings; unsure = word confidence below {LOW_CONFIDENCE}\n")
for name in a.models.split(","):
    model = whisper.load_model(name)
    for prompt_kind in a.prompts.split(","):
        errors, total, secs, kept, ref_fill, by_group = 0.0, 0, 0.0, 0, 0, {}
        unsure_n = unsure_wrong = wrong_n = 0
        for r in rows:
            t = time.time()
            prompt = build_prompt(r.get("question"), use_context=(prompt_kind == "context"))
            result = model.transcribe(os.path.join(base, r["file"]), fp16=False, language="en", temperature=0.0,
                                      condition_on_previous_text=False, initial_prompt=prompt,
                                      word_timestamps=True)
            secs += time.time() - t
            hyp = result["text"]
            e, n = wer(r["reference"], hyp)
            errors += e * n
            total += n
            rf = sum(w in FILLERS for w in words(r["reference"]))
            ref_fill += rf
            kept += min(rf, sum(w in FILLERS for w in words(hyp)))
            g = by_group.setdefault(r.get(a.group, "all") if a.group else "all", [0.0, 0])
            g[0] += e * n
            g[1] += n
            # confidence of each recognised token
            toks, probs = [], []
            for seg in result.get("segments", []):
                for w in seg.get("words", []):
                    for tk in words(w["word"]):
                        toks.append(tk)
                        probs.append(float(w.get("probability", 1.0)))
            wrong = wrong_hyp_words(r["reference"], toks)
            unsure = {j for j, p in enumerate(probs) if p < LOW_CONFIDENCE}
            unsure_n += len(unsure)
            unsure_wrong += len(unsure & wrong)
            wrong_n += len(wrong)
        print(f"whisper-{name}, {prompt_kind} prompt: WER {errors / max(1, total):.1%} over {total} words, "
              f"{secs / max(1, len(rows)):.1f} s per answer, fillers kept {kept}/{ref_fill}")
        print(f"   unsure words: precision {unsure_wrong / max(1, unsure_n):.0%} ({unsure_wrong}/{unsure_n}), "
              f"recall {unsure_wrong / max(1, wrong_n):.0%} ({unsure_wrong}/{wrong_n} wrongly recognised words)")
        if a.group:
            for g, (e, n) in sorted(by_group.items()):
                print(f"   {a.group}={g}: WER {e / max(1, n):.1%} ({n} words)")
