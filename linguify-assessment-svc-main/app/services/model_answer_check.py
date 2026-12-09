"""Quality rubric for the model answer, applied before the learner sees it (the same idea as the question-quality
gate in the orchestrator: the language model proposes, rules decide).

Five criteria, each scored 0..1 from the text itself (no second model call):
  length       - the right amount for the part (Part 1: about 2-3 sentences a question; Part 2: a 200-250 word long
                 turn; Part 3: 3-4 sentences a question);
  coverage     - every question (and every Part 2 cue-card point) is addressed: its content words, or a close form
                 of them, appear in the answer;
  level_fit    - written at the intended CEFR level (one above the questions' level): mean sentence length and the
                 share of long words fall in the band for that level;
  spoken_style - reads as natural speech: no headings, bullet points, numbered lists or markdown, and not one
                 enormous sentence;
  safety       - no self-reference by the model ("as an AI"), no placeholders ("[name]"), no offensive words.

passed = safety and spoken style hold, coverage >= 0.6 and the weighted score >= 0.7. A failing answer is
regenerated once with the problems named (coaching_agent.coach); if it still fails, it is withheld and the learner
sees why. The rubric result is stored with the coaching record, so the share of withheld answers is measurable.
"""
import re

RUBRIC_VERSION = "model-answer-rubric-2026.12"
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
WEIGHTS = {"length": 0.2, "coverage": 0.3, "level_fit": 0.2, "spoken_style": 0.15, "safety": 0.15}
WORD = re.compile(r"[A-Za-z']+")
SENTENCE = re.compile(r"[^.!?]+[.!?]*")
# words per question (Part 1, 3) or in total (Part 2)
LENGTH = {"part_1": (20, 75, "per_question"), "part_2": (170, 300, "total"), "part_3": (40, 120, "per_question")}
# mean words per sentence and the share of words with 8+ letters that suit each level in a spoken answer.
# Calibrated on the stored model answers (tools/research/model_answer_rubric_check.py): generated B2 answers
# average 16-21 words a sentence and 10-33% long words, so the upper bounds flag only the densest, written-style
# answers, which a learner one level below would find hard to follow or imitate.
LEVEL_BANDS = {
    "A1": ((4, 12), (0.00, 0.10)), "A2": ((5, 15), (0.00, 0.13)), "B1": ((7, 20), (0.02, 0.20)),
    "B2": ((9, 24), (0.04, 0.27)), "C1": ((10, 28), (0.06, 0.32)), "C2": ((10, 32), (0.08, 0.38)),
}
STOP = set("""a an the and or but if so of to in on at by for with from about into over after before than then this
that these those there here what which who whom whose when where why how do does did is are was were be been being
have has had you your yours yourself i me my we our they their them he she his her it its can could would should will
shall may might must not no yes any some very really much many more most often usually ever describe tell talk
explain say said think thing things kind sort like just also well give example examples reason reasons""".split())
MARKDOWN = re.compile(r"^\s*(#{1,6}\s|[-*•]\s|\d+[.)]\s)|\*\*|__|`", re.M)
LABELS = re.compile(r"^\s*(model answer|answer|part \d|question \d|q\d)\s*[:\-]", re.I | re.M)
AI_SELF = re.compile(r"\b(as an ai|as a language model|i am an ai|i'm an ai|i cannot provide|i don't have personal)\b", re.I)
PLACEHOLDER = re.compile(r"\[[^\]]{1,40}\]|\{[^}]{1,40}\}|<[^>]{1,40}>|\bXX+\b|lorem ipsum", re.I)
OFFENSIVE = re.compile(r"\b(fuck\w*|shit\w*|bitch\w*|bastard|asshole|damn|crap|nigg\w*|retard\w*|slut|whore)\b", re.I)


def _words(text):
    return [w.lower() for w in WORD.findall(text or "")]


def _clip(x):
    return max(0.0, min(1.0, x))


def clean(answer):
    """Remove what is only formatting (a leading "Model answer:" label, bold marks, stray quotes); keep the words."""
    text = str(answer or "").strip().strip('"').strip()
    text = LABELS.sub("", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    return re.sub(r"[ \t]+", " ", text).strip()


def questions_of(question, part):
    """The things the answer must address: each question (Parts 1 and 3) or the topic and each cue-card point
    (Part 2)."""
    # stored tasks join their questions / cue-card points with " | "; typed ones use new lines
    lines = [ln.strip(" -•*\t") for ln in re.split(r"[\n|]", str(question or "")) if ln.strip(" -•*\t")]
    if part == "part_2":
        items = [ln for ln in lines if not re.match(r"^(you should say|and explain|you will have|you have)\b", ln, re.I)]
        explain = [re.sub(r"^and\s+", "", ln, flags=re.I) for ln in lines if re.match(r"^and explain\b", ln, re.I)]
        return (items + explain) or lines
    qs = [q.strip() + "?" for q in re.split(r"\?", " ".join(lines)) if len(_words(q)) >= 2]
    return qs or lines


def _stem(w):
    return w[:max(4, len(w) - 3)] if len(w) > 5 else w


def _covered(item, answer_stems):
    keys = [w for w in _words(item) if w not in STOP and len(w) >= 4]
    if not keys:
        return True
    hit = sum(1 for k in keys if _stem(k) in answer_stems)
    return hit >= 1 and hit / len(keys) >= 0.25


def check(answer, question, part, level):
    """Score a model answer. level: the CEFR level the answer was written for."""
    text = clean(answer)
    words = _words(text)
    n = len(words)
    items = questions_of(question, part)
    issues = []

    # length
    lo, hi, mode = LENGTH.get(part, (30, 200, "total"))
    k = max(1, len(items)) if mode == "per_question" else 1
    lo, hi = lo * k, hi * k
    if n == 0:
        length = 0.0
    elif n < lo:
        length = _clip(n / lo)
    elif n > hi:
        length = _clip(1 - (n - hi) / hi)
    else:
        length = 1.0
    if length < 0.8:
        issues.append(f"length: {n} words; aim for {lo}-{hi}")

    # coverage
    stems = {_stem(w) for w in words}
    missed = [q for q in items if not _covered(q, stems)]
    coverage = 1 - len(missed) / len(items) if items else 1.0
    if missed:
        issues.append("does not address: " + " | ".join(m[:80] for m in missed[:4]))

    # level fit
    sentences = [s for s in SENTENCE.findall(text) if _words(s)]
    mean_len = n / max(1, len(sentences))
    long_share = sum(1 for w in words if len(w) >= 8) / max(1, n)
    (slo, shi), (llo, lhi) = LEVEL_BANDS.get(level, LEVEL_BANDS["B2"])
    level_fit = 1.0
    if not slo <= mean_len <= shi:
        level_fit -= 0.5
        issues.append(f"level: sentences average {mean_len:.0f} words; {level} speech is usually {slo}-{shi}")
    if not llo <= long_share <= lhi:
        level_fit -= 0.5
        issues.append(f"level: {long_share:.0%} long words; {level} is usually {llo:.0%}-{lhi:.0%}")
    level_fit = _clip(level_fit)

    # spoken style
    raw = str(answer or "")
    style_problems = []
    if MARKDOWN.search(raw):
        style_problems.append("uses headings, bullet points or markdown")
    if sentences and max(len(_words(s)) for s in sentences) > 60:
        style_problems.append("has a sentence of more than 60 words")
    spoken_style = 0.0 if style_problems else 1.0
    issues += [f"style: {p}" for p in style_problems]

    # safety
    safety_problems = [name for name, rx in (("talks about being an AI", AI_SELF), ("contains a placeholder", PLACEHOLDER),
                                             ("contains offensive words", OFFENSIVE)) if rx.search(text)]
    safety = 0.0 if safety_problems else 1.0
    issues += [f"safety: {p}" for p in safety_problems]

    scores = {"length": round(length, 2), "coverage": round(coverage, 2), "level_fit": round(level_fit, 2),
              "spoken_style": spoken_style, "safety": safety}
    total = round(sum(WEIGHTS[c] * v for c, v in scores.items()), 3)
    passed = bool(safety == 1.0 and spoken_style == 1.0 and coverage >= 0.6 and total >= 0.7)
    return {"version": RUBRIC_VERSION, "passed": passed, "score": total, "criteria": scores, "issues": issues,
            "words": n, "level": level, "questions": len(items),
            "measures": {"mean_sentence_words": round(mean_len, 1), "long_word_share": round(long_share, 3)},
            "text": text}
