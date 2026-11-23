"""Stage A hard gates of the Question Quality Rubric (thesis Section 3.6.1) for generated tasks.

Implemented gates: safety (keyword policy), level declared, format fit, clarity, construct fit
(analytical framing for Part 3) and duplicate control against the research-derived banks.
Duplicate control uses word-frequency cosine similarity; the rubric's sentence-embedding
similarity is the planned replacement.
"""
import json, math, os, re
from collections import Counter

BANK_PATH = os.getenv("BANKS_JSON", os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "banks.json"))  # Linguify new\data
BANKS = json.load(open(BANK_PATH, encoding="utf-8"))

STOP = set("a an the of to in on for and or is are do does did you your i me my we our it its this that these "
           "those be been was were what which who how why when where would could should can will with about as at "
           "by from have has had there their they them than then so if not any some more most".split())
UNSAFE = re.compile(r"\b(sex|sexual|porn|kill|suicide|drugs?|weapon|gun|terror\w*|religio\w*|caste|ethnic\w*|"
                    r"politic\w*|abortion|gambl\w*|alcohol)\b", re.I)
ANALYTIC = re.compile(r"\b(why|how|extent|compare|comparison|impact|should|future|evaluate|role|influence|"
                      r"advantages?|disadvantages?|benefits?|effects?|agree|important|change)\b", re.I)

REJECT_SIM, REVIEW_SIM = 0.85, 0.75


def _vec(text):
    return Counter(w for w in re.findall(r"[a-z']+", text.lower()) if w not in STOP)


def _cos(a, b):
    num = sum(a[k] * b[k] for k in a if k in b)
    den = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
    return num / den if den else 0.0


def _bank_texts(part):
    if part == "part_1":
        return [q["q"] for t in BANKS["part_1"] for q in t["questions"]]
    if part == "part_2":
        return [c["cue"] + " " + " ".join(c["bullets"]) for c in BANKS["part_2"]]
    return [q["q"] for q in BANKS["part_3"]]


BANK_VECS = {p: [_vec(t) for t in _bank_texts(p)] for p in ("part_1", "part_2", "part_3")}


def max_bank_similarity(part, texts):
    sims = [max((_cos(_vec(t), b) for b in BANK_VECS[part]), default=0.0) for t in texts if t.strip()]
    return round(max(sims), 3) if sims else 0.0


def task_texts(part, task):
    if part == "part_2":
        return [task.get("cue_card", "") + " " + " ".join(task.get("bullets", []))]
    return task.get("questions", [])


def check(part, pathway, task):
    """Returns (passed, gate_results). gate_results maps each gate to True/False, plus similarity."""
    texts = task_texts(part, task)
    joined = " ".join(texts)
    g = {}
    g["safety"] = not UNSAFE.search(joined + " " + str(task.get("topic", "")))
    g["level_declared"] = pathway in ("IELTS", "CEFR") and bool(task.get("target_level"))
    if part == "part_1":
        qs = task.get("questions", [])
        g["format_fit"] = len(qs) == 4
        g["clarity"] = all(q.strip().endswith("?") and len(q.split()) <= 25 for q in qs)
        g["construct_fit"] = True
    elif part == "part_2":
        bullets = task.get("bullets", [])
        g["format_fit"] = task.get("cue_card", "").lower().startswith(("describe", "talk about")) and 3 <= len(bullets) <= 4
        g["clarity"] = len(task.get("cue_card", "").split()) <= 25 and all(len(b.split()) <= 15 for b in bullets)
        g["construct_fit"] = bool(task.get("closing"))
    else:
        qs = task.get("questions", [])
        share = sum(1 for q in qs if ANALYTIC.search(q)) / max(1, len(qs))
        g["format_fit"] = 3 <= len(qs) <= 5
        g["clarity"] = all(q.strip().endswith("?") and len(q.split()) <= 35 for q in qs)
        g["construct_fit"] = share >= 0.75
    sim = max_bank_similarity(part, texts)
    g["duplicate_control"] = sim < REJECT_SIM
    g["max_bank_similarity"] = sim
    g["needs_review"] = REVIEW_SIM <= sim < REJECT_SIM
    passed = all(v for k, v in g.items() if k not in ("max_bank_similarity", "needs_review"))
    return passed, g
