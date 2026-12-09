"""Experiment E2, repeated (thesis Section 8.4.3): does the three-run median make scores more consistent?

Five constructed Part 3 answers of clearly increasing quality (written as transcripts, so speech recognition is
not part of the test) are scored repeatedly by the production assessor in two configurations:
  single  one assessor run per scoring (the design evaluated in the thesis)
  median3 three runs in parallel, median per criterion (the current production design)
Each answer is scored --reps times in each configuration with the same syntax report, so the only source of
variation is the assessor. Reported: Spearman rho between intended rank and score, mean and mid-band
within-answer SD, the range for each answer, and how often the two strongest answers hit the band-9 ceiling.

usage (from "Linguify new"):
  linguify-assessment-svc-main\\.venv\\Scripts\\python.exe tools\\research\\consistency_test.py [--reps 5]
Cost: about reps x 5 x 4 assessor calls (100 for --reps 5). Results go to tools/research/results/.
"""
import argparse
import json
import os
os.environ.setdefault("LLM_USAGE_TAG", "research")  # keep research calls out of the production cost report
import statistics as st
import sys
from datetime import datetime

SVC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-assessment-svc-main")
sys.path.insert(0, os.path.abspath(SVC))
os.chdir(os.path.abspath(SVC))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(SVC, ".env"))
import google.generativeai as genai  # noqa: E402

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
from app.services.syntax_agent import SyntaxAgent  # noqa: E402
from app.services.assessor_agent import AssessorAgent  # noqa: E402
from app.services import rule_metrics  # noqa: E402

QUESTION = "How has technology changed the way people communicate with their families and friends?"
# intended quality rises from T1 to T5 (researcher-written, as in the thesis; intended, not examiner-rated)
ANSWERS = [
    ("T1 very limited", "Technology is good. I use phone. I talk my mother."),
    ("T2 limited", "I think technology change communication very much. Before people write letter but now we "
                   "use phone and WhatsApp. It is more fast. I talk with my friends every day with message. "
                   "But sometime old people don't know how to use."),
    ("T3 modest", "Well, technology has changed communication a lot. In the past people usually wrote letters "
                  "or visited each other, but now most of us use smartphones and apps like WhatsApp or "
                  "Facebook. For example, I can call my cousin in Australia with video for free, which was "
                  "impossible before. However, I think people meet face to face less than before, so "
                  "sometimes relationships are not so close."),
    ("T4 competent", "I'd say technology has transformed the way we keep in touch, mostly for the better. "
                     "Messaging apps and video calls mean that distance hardly matters any more; my brother "
                     "works in Dubai, yet we chat almost every evening and he still feels part of family "
                     "decisions. On the other hand, constant connection can make conversations rather "
                     "shallow, because people send quick emojis instead of talking properly. So overall it "
                     "has made communication more frequent, although not necessarily more meaningful."),
    ("T5 very good", "Technology has fundamentally reshaped how we communicate, and I think the effects are "
                     "genuinely mixed. On the positive side, instant messaging and video calls have virtually "
                     "eliminated the cost of distance: families scattered across continents can share "
                     "everyday moments in real time, which was unthinkable a generation ago. That said, the "
                     "sheer ease of contact has arguably diluted its value. When a reply takes seconds, "
                     "people tend to communicate in fragments rather than having sustained conversations, "
                     "and some research suggests that this can leave relationships feeling more connected "
                     "on the surface but less intimate underneath. Personally, I try to strike a balance by "
                     "reserving longer calls for the people who matter most."),
]

ap = argparse.ArgumentParser()
ap.add_argument("--reps", type=int, default=5)
ap.add_argument("--pathway", default="IELTS")
args = ap.parse_args()

syntax, assessor = SyntaxAgent(), AssessorAgent()


def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a, b):
    ra, rb = ranks(a), ranks(b)
    ma, mb = st.mean(ra), st.mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else float("nan")


results = {"single": {}, "median3": {}}
for idx, (label, text) in enumerate(ANSWERS, 1):
    # no audio: only the text measures (word count, MTLD, fillers). Timing measures are left out rather than
    # sent as zeros, which the assessor would read as no speech at all.
    full = rule_metrics.compute(text, [], "part_3")
    metrics = {k: v for k, v in full.items() if k in ("word_count", "filled_pauses", "mtld")}
    metrics["note"] = "text input: speaking time and pauses not measured"
    report = syntax.analyze(text)
    cap = rule_metrics.score_cap(full, args.pathway)  # without timings the cap uses the word count only
    for config, runs in (("single", 1), ("median3", 3)):
        scores = []
        for _ in range(args.reps):
            r = assessor.synthesize(report, args.pathway, "study", "study", transcript=text, question=QUESTION,
                                    metrics=metrics, part="part_3", score_cap=cap, runs=runs, sync=False)
            scores.append(r.get("score"))
        results[config][label] = scores
        print(f"{label:<16} {config:<8} {scores}", flush=True)

print()
summary = {}
for config, by_answer in results.items():
    intended, got = [], []
    for i, (label, _) in enumerate(ANSWERS, 1):
        for s in by_answer[label]:
            if s is not None:
                intended.append(i)
                got.append(s)
    sds = {label: st.pstdev([s for s in v if s is not None]) for label, v in by_answer.items()}
    means = [st.mean([s for s in by_answer[lab] if s is not None]) for lab, _ in ANSWERS]
    ceiling = sum(1 for lab, _ in ANSWERS[3:] for s in by_answer[lab] if s is not None and s >= 9.0)
    summary[config] = {
        "spearman_all_scorings": round(spearman(intended, got), 3),
        "means_in_intended_order": all(a < b for a, b in zip(means, means[1:])),
        "mean_within_answer_sd": round(st.mean(sds.values()), 3),
        "mid_band_sd_T3_T4": round(st.mean([sds[ANSWERS[2][0]], sds[ANSWERS[3][0]]]), 3),
        "ranges": {lab: [min(v), max(v)] for lab, v in by_answer.items()},
        "band9_ceiling_hits_T4_T5": f"{ceiling}/{2 * args.reps}",
    }
    print(config, json.dumps(summary[config], indent=1))

out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(out_dir, exist_ok=True)
path = os.path.join(out_dir, f"consistency_{datetime.now():%Y%m%d_%H%M}.json")
json.dump({"question": QUESTION, "answers": ANSWERS, "pathway": args.pathway, "reps": args.reps,
           "scores": results, "summary": summary, "model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash")},
          open(path, "w", encoding="utf-8"), indent=1)
print("written", path)
