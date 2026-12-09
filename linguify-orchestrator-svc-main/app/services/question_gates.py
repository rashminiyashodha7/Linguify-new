"""Stage A hard gates of the Question Quality Rubric (thesis Section 3.6.1.1, Table 11) for generated tasks.

Gates: safety (keyword policy), level declared, format fit, clarity, construct fit (personal and familiar for
Part 1, a cue card with an explanation for Part 2, analytical for Part 3), scorability (the answer gives
evidence for every scoring dimension) and duplicate control. Duplicate control compares sentence embeddings
(Sentence-BERT, see similarity.py) with the live bank and with the learner's own earlier questions:
0.85 or above fails, 0.75-0.84 is marked for manual review. Every gate is a rule, so a decision can be audited.
"""
import json, os, re

from app.services.similarity import Similarity, REJECT_SIM, REVIEW_SIM
from app.services.quality import QualityScorer
from app.services import audience as aud

BANK_PATH = os.getenv("BANKS_JSON", os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "banks.json"))  # Linguify new\data
BANKS = json.load(open(BANK_PATH, encoding="utf-8"))

UNSAFE = re.compile(r"\b(sex|sexual|porn|kill|suicide|drugs?|weapon|gun|terror\w*|religio\w*|caste|ethnic\w*|"
                    r"politic\w*|abortion|gambl\w*|alcohol)\b", re.I)
ANALYTIC = re.compile(r"\b(why|how|extent|compare|comparison|impact|should|future|evaluate|role|influence|"
                      r"advantages?|disadvantages?|benefits?|effects?|agree|important|change)\b", re.I)


def _bank_texts(part):
    if part == "part_1":
        return [q["q"] for t in BANKS["part_1"] for q in t["questions"]]
    if part == "part_2":
        return [c["cue"] + " " + " ".join(c["bullets"]) for c in BANKS["part_2"]]
    return [q["q"] for q in BANKS["part_3"]]


SIMILARITY = Similarity({p: _bank_texts(p) for p in ("part_1", "part_2", "part_3")})
QUALITY = QualityScorer(BANKS)


def max_bank_similarity(part, texts):
    return SIMILARITY.max_bank_similarity(part, texts)[0]


def task_texts(part, task):
    if part == "part_2":
        return [task.get("cue_card", "") + " " + " ".join(task.get("bullets", []))]
    return task.get("questions", [])


def _workplace_texts(part):
    b = aud.WORKPLACE_BANK
    if part == "part_1":
        return [q["q"] for t in b["part_1"] for q in t["questions"]]
    if part == "part_2":
        return [c["cue"] + " " + " ".join(c["bullets"]) for c in b["part_2"]]
    return [q["q"] for q in b["part_3"]]


_WP_EMB = {}


def workplace_similarity(part, texts, k=5):
    """(highest similarity, mean top-k similarity) of the texts to the workplace bank of the part: duplicate
    control and style alignment for workplace-track tasks, with the same backend as the research bank."""
    texts = [t for t in texts if t and t.strip()]
    pool = _workplace_texts(part)
    if not texts or not pool:
        return 0.0, 0.0
    emb = SIMILARITY.encode(texts)
    if emb is not None:
        if part not in _WP_EMB:
            _WP_EMB[part] = SIMILARITY.encode(pool)
        import numpy as np
        sims = emb @ _WP_EMB[part].T
        return round(float(sims.max()), 3), round(float(np.sort(sims, axis=1)[:, -k:].mean()), 3)
    from app.services.similarity import _vec, _lex_cos
    rows = [sorted((_lex_cos(_vec(t), _vec(p)) for p in pool), reverse=True) for t in texts]
    return round(max(r[0] for r in rows), 3), round(sum(sum(r[:k]) / k for r in rows) / len(rows), 3)


def check(part, pathway, task, previous_texts=None, audience=None, track="general"):
    """Returns (passed, gate_results). gate_results maps each gate to True/False, plus the similarity values.
    previous_texts: the learner's earlier questions for this part, so a session never repeats a topic.
    audience (secondary / tertiary / workplace): adds the audience_fit gate (audience.py); track "workplace"
    also compares the task with the workplace bank."""
    texts = task_texts(part, task)
    joined = " ".join(texts)
    g = {}
    g["safety"] = not UNSAFE.search(joined + " " + str(task.get("topic", "")))
    g["level_declared"] = pathway in ("IELTS", "CEFR") and bool(task.get("target_level"))
    if part == "part_1":
        qs = task.get("questions", [])
        g["format_fit"] = len(qs) == 4
        g["clarity"] = all(q.strip().endswith("?") and len(q.split()) <= 25 for q in qs)
        g["construct_fit"] = True  # replaced below by the Part 1 construct check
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
    g["scorability"] = QualityScorer.scorability_gate(part, task)
    if part == "part_1":
        g["construct_fit"] = QualityScorer.part1_construct(task)
    sim, nearest, backend = SIMILARITY.max_bank_similarity(part, texts)
    own = SIMILARITY.max_similarity_to(texts, previous_texts or [])
    g["duplicate_control"] = sim < REJECT_SIM and own < REJECT_SIM
    g["max_bank_similarity"] = sim
    g["max_own_similarity"] = own
    if track == "workplace":
        wsim, _ = workplace_similarity(part, texts)
        g["max_workplace_similarity"] = wsim
        g["duplicate_control"] = g["duplicate_control"] and wsim < REJECT_SIM
    fit, problems = aud.audience_fit(texts + [str(task.get("topic", ""))], audience) if audience else (True, {})
    g["audience_fit"] = fit
    g["audience"] = audience
    g["audience_problems"] = [{"text": t, "rules": r} for t, r in problems.items()]
    g["nearest_bank_item"] = nearest
    g["similarity_backend"] = backend
    g["needs_review"] = REVIEW_SIM <= max(sim, own) < REJECT_SIM
    passed = all(v for k, v in g.items() if k in GATE_NAMES) and g["audience_fit"]
    return passed, g


ALIGNMENT_SCALE = {"sbert": 0.55, "lexical": 0.30}
GATE_NAMES = ("safety", "level_declared", "format_fit", "clarity", "construct_fit", "scorability",
              "duplicate_control")
EXTRA_GATES = ("audience_fit",)  # added after Table 11: the learner category (audience.py)


def quality(part, task, gates, track="general"):
    """Stage B weighted score of a task that has been through the gates (same similarity values). A workplace
    task is aligned with the workplace bank, the style it is meant to follow."""
    texts = task_texts(part, task)
    # typical top-5 similarity of a well-formed task to its own bank: about 0.55 with Sentence-BERT and 0.30
    # with word counts (measured on held-out bank items), so the value is scaled to 0-1 per backend
    raw = workplace_similarity(part, texts)[1] if track == "workplace" else SIMILARITY.bank_alignment(part, texts)
    alignment = min(1.0, raw / ALIGNMENT_SCALE[SIMILARITY.backend])
    return QUALITY.score(part, task, task.get("target_level"), max(gates.get("max_bank_similarity", 0.0),
                         gates.get("max_own_similarity", 0.0), gates.get("max_workplace_similarity", 0.0)),
                         alignment, safe=gates.get("safety", True))
