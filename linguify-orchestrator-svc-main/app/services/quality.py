"""Stage B of the Question Quality Rubric (thesis Section 3.6.1.2, Table 12, Eq. 3.4 and 3.5).

Every criterion is computed from measurable signals of the task text, so a decision can be reproduced and
audited. The signals are deliberately simple rules (they are proxies for the reviewer form, not a trained
model); expert review of a sample (tools/research/export_question_review.py) measures how far they agree.

    FinalScore = sum(w_i * s_i) * 100, weights as in Table 12
    >= 80  promote    65-79  revise    < 65  reject
    critical override: unsafe, severely unclear, wrong part, strongly unfair or unscorable -> reject

Part recognition (Eq. 3.5): P1 = 0.40 F + 0.25 S_short + 0.20 T_personal + 0.15 (1 - A), with analogous
scores for Parts 2 and 3. The highest score is the predicted part; a task whose intended part is not predicted,
or scores below 0.60, is malformed.

Level fit uses a lexical difficulty index calibrated on the 1,000 level-tagged Part 1 bank questions.
"""
import re
import statistics

LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
WEIGHTS = {"construct_alignment": 0.20, "level_fit": 0.20, "clarity": 0.15, "response_elicitation": 0.15,
           "fairness_safety": 0.10, "originality": 0.10, "scorability": 0.10}
THRESHOLDS = {"construct_alignment": 0.75, "level_fit": 0.75, "clarity": 0.80, "response_elicitation": 0.75,
              "fairness_safety": 0.90, "originality": 0.25, "scorability": 0.75}
PROMOTE, REVISE, PART_MIN = 80, 65, 0.60

WORD = re.compile(r"[A-Za-z']+")
OPEN_START = re.compile(r"^\s*(what|why|how|which|where|when|who|whom|whose|describe|tell|talk|explain|in what|"
                        r"to what|compare|evaluate|discuss|give)\b", re.I)
CLOSED_START = re.compile(r"^\s*(do|does|did|are|is|was|were|have|has|had|can|could|will|would|should|shall|may|"
                          r"might|must)\b", re.I)
OPEN_TAIL = re.compile(r"\b(why|how|explain|describe|reasons?|in what way|or not|or)\b", re.I)
PERSONAL = re.compile(r"\b(you|your|yours|yourself)\b", re.I)
ABSTRACT = re.compile(r"\b(society|societies|people in general|government|generation|generations|economy|economic|"
                      r"global|globalisation|globalization|culture|cultural|technology|environment|future|extent|"
                      r"impact|influence|role|values?|policy|policies|community|communities|public|modern|"
                      r"countries|nations?|institutions?|individuals|citizens|trend|long-term|benefits?|"
                      r"advantages?|disadvantages?|consequences?|responsibility)\b", re.I)
EVERYDAY = re.compile(r"\b(home|house|family|friends?|food|eat|cook|school|work|job|weekend|morning|evening|hobby|"
                      r"hobbies|music|film|films|movie|movies|sport|sports|weather|travel|holiday|holidays|phone|"
                      r"shopping|clothes|book|books|games?|pets?|walk|sleep|study|studies|neighbourhood|"
                      r"neighborhood|city|town|village|park|birthday|transport|bus|car|bicycle|daily|usually|often|"
                      r"like|enjoy|favourite|favorite)\b", re.I)
ANALYTIC = re.compile(r"\b(why|how|extent|compare|comparison|impact|should|future|evaluate|role|influence|"
                      r"advantages?|disadvantages?|benefits?|effects?|agree|important|change|differ|difference|"
                      r"in what ways?|reasons?|affect|explain)\b",
                      re.I)
SUBORDINATE = re.compile(r"\b(that|which|who|whom|because|although|though|if|when|while|whether|unless|since)\b",
                         re.I)
VAGUE = re.compile(r"\b(thing|things|stuff|etc|something|somehow|whatever|kind of|sort of)\b", re.I)
PAST = re.compile(r"\b(did|was|were|used to|when you were|ever|last|remember|childhood|ago|first time)\b", re.I)
FUTURE = re.compile(r"\b(will|would|future|plan|plans|next|going to|imagine|if)\b", re.I)
REASON = re.compile(r"\b(why|explain|reasons?|because|compare|how|advantages?|disadvantages?|opinion)\b", re.I)
BIAS = re.compile(r"\b(men|women|boys|girls|male|female)\b.{0,30}\b(should|better|worse|naturally|always|never)\b|"
                  r"\b(race|racial|religion|religious|caste|ethnic|ethnicity|tribe|skin colou?r)\b", re.I)
SENSITIVE = re.compile(r"\b(death|died|die|dying|funeral|illness|disease|disabilit\w*|divorce|war|politic\w*|"
                       r"election|crime|prison|debt|poverty|abuse|violence|accident|terror\w*|sex\w*)\b", re.I)
CULTURAL = re.compile(r"\b(christmas|thanksgiving|halloween|easter|snow|skiing|baseball|american football|"
                      r"super bowl|prom|fraternity|sorority|dollars?|pounds sterling|your state|college football|"
                      r"the nhs|4th of july|independence day)\b", re.I)
AGE = re.compile(r"\b(alcohol|beer|wine|drunk|nightclub|clubbing|dating|date someone|romantic|boyfriend|"
                 r"girlfriend|gambl\w*|casino|smoking|cigarettes?|vaping|lottery)\b", re.I)
JARGON = re.compile(r"\b\d{3,}\b|\b(algorithm|blockchain|cryptocurrency|macroeconomic|photosynthesis|"
                    r"quantum|jurisprudence|epidemiolog\w*)\b", re.I)


def _words(text):
    return WORD.findall(text or "")


def _difficulty(text):
    """Lexical difficulty index of one question: mean word length, share of long words, length in words."""
    w = _words(text)
    if not w:
        return 0.0
    mean_len = sum(len(x) for x in w) / len(w)
    long_share = sum(1 for x in w if len(x) >= 8) / len(w)
    return mean_len + 6 * long_share + 0.08 * len(w)


def _calibrate(banks):
    by_level = {lv: [] for lv in LEVELS}
    for topic in banks.get("part_1", []):
        for q in topic["questions"]:
            if q.get("level") in by_level:
                by_level[q["level"]].append(_difficulty(q["q"]))
    means = {lv: statistics.mean(v) for lv, v in by_level.items() if v}
    spread = statistics.pstdev([d for v in by_level.values() for d in v]) or 1.0
    return means, spread


def _clip(x):
    return max(0.0, min(1.0, x))


def _share(items, test):
    items = [i for i in items if i and i.strip()]
    return sum(1 for i in items if test(i)) / len(items) if items else 0.0


# "Do you think ...", "in your country" address the speaker but ask about society: an opinion framing typical of
# Part 3, not the personal talk of Part 1
OPINION_FRAME = re.compile(r"\b(do|would|did|don't) you (think|agree|believe|say|feel that|expect|imagine)\b|"
                           r"\bin your (opinion|view|country|culture|society|city)\b|\bwhat do you think\b|"
                           r"\bto what extent do you\b|\bhow do you think\b", re.I)


def _personal(text):
    return bool(PERSONAL.search(OPINION_FRAME.sub(" ", text or "")))


def _is_open(q):
    return bool(OPEN_START.search(q)) or (bool(CLOSED_START.search(q)) and bool(OPEN_TAIL.search(q)))


def task_texts(part, task):
    if part == "part_2":
        return [task.get("cue_card", "")] + list(task.get("bullets", [])) + [task.get("closing", "")]
    return list(task.get("questions", []))


class QualityScorer:
    def __init__(self, banks):
        self.level_means, self.spread = _calibrate(banks)

    # --- Eq. 3.5: which part does this task look like? ------------------------------------------------------
    def recognition(self, task):
        qs = [q for q in task.get("questions", []) if q and q.strip()]
        cue = task.get("cue_card", "") or ""
        bullets = task.get("bullets", []) or []
        closing = task.get("closing", "") or ""
        texts = qs or [cue]
        personal = _share(texts, _personal)
        abstract = _share(texts, lambda t: ABSTRACT.search(t))
        familiar = _share(texts, lambda t: EVERYDAY.search(t) or _personal(t))
        short = statistics.mean(_clip((30 - len(_words(t))) / 15) for t in texts) if texts else 0.0
        analytic = _share(texts, lambda t: ANALYTIC.search(t))
        long_fit = statistics.mean(1.0 if 8 <= len(_words(t)) <= 40 else 0.4 for t in texts) if texts else 0.0
        cue_shape = 1.0 if re.match(r"^\s*(describe|talk about)\b", cue, re.I) and 3 <= len(bullets) <= 4 else 0.0
        not_card = 1 - 0.6 * cue_shape  # a cue-card shape belongs to Part 2
        p1 = (0.40 * familiar + 0.25 * short + 0.20 * personal + 0.15 * (1 - abstract)) * not_card
        p2 = (0.40 * cue_shape + 0.25 * (1.0 if re.search(r"\bexplain\b", closing, re.I) else 0.0)
              + 0.20 * (1.0 if PERSONAL.search(cue + " " + " ".join(bullets)) else 0.0)
              + 0.15 * (1.0 if cue and len(qs) <= 1 else 0.0))
        p3 = (0.40 * analytic + 0.25 * abstract + 0.20 * (1 - personal * 0.5) + 0.15 * long_fit) * not_card
        scores = {"part_1": round(p1, 3), "part_2": round(p2, 3), "part_3": round(p3, 3)}
        ranked = sorted(scores, key=scores.get, reverse=True)
        return {"scores": scores, "predicted": ranked[0],
                "margin": round(scores[ranked[0]] - scores[ranked[1]], 3)}

    def estimated_level(self, texts):
        if not texts or not self.level_means:
            return None
        d = statistics.mean(_difficulty(t) for t in texts)
        return min(self.level_means, key=lambda lv: abs(self.level_means[lv] - d))

    # --- Table 12 -------------------------------------------------------------------------------------------
    def score(self, part, task, target_level, similarity, bank_alignment, safe=True):
        """similarity: highest similarity to the live bank (or the learner's earlier questions);
        bank_alignment: resemblance to the bank's style for the part, already scaled to 0-1."""
        texts = [t for t in task_texts(part, task) if t and t.strip()]
        prompts = texts if part != "part_2" else [task.get("cue_card", "")] + list(task.get("bullets", []))
        joined = " ".join(texts)
        rec = self.recognition(task if part != "part_2" else {**task, "questions": []})
        if part == "part_2":
            open_share = 1.0
        elif part == "part_1":  # "Do you like ...?" is standard in Part 1 and the candidate is expected to extend
            open_share = statistics.mean(1.0 if _is_open(t) else 0.5 if _personal(t) else 0.0 for t in prompts)
        else:
            open_share = _share(prompts, _is_open)
        analytic = _share(prompts, lambda t: ANALYTIC.search(t))
        abstract = _share(prompts, lambda t: ABSTRACT.search(t))
        personal = _share(prompts, _personal)

        # construct alignment: resembles the bank's style for the part, is recognised as the part, covers it
        coverage = {"part_1": min(1.0, personal / 0.75) * (1 - max(0.0, abstract - 0.5)),
                    "part_2": 1.0 if task.get("closing") and 3 <= len(task.get("bullets", [])) <= 4 else 0.5,
                    "part_3": min(1.0, analytic / 0.75)}[part]
        task_type = rec["scores"][part] if rec["predicted"] == part else rec["scores"][part] * 0.5
        construct = 0.45 * _clip(bank_alignment) + 0.30 * _clip(task_type / 0.75) + 0.25 * coverage

        # level fit
        est = self.estimated_level([t for t in prompts if t.strip()])
        if est and target_level in LEVELS:
            gap = LEVELS.index(est) - LEVELS.index(target_level)
            if part == "part_1":
                lexical = _clip(1 - max(0, abs(gap) - 1) / 2)
            else:  # longer and more abstract by design; the Part 1 calibration can only show "too easy"
                lexical = _clip(1 - max(0, -gap - 1) / 2)
        else:
            est, lexical = None, 0.7
        topic = {"part_1": 1 - abstract * 0.6, "part_2": 1 - abstract * 0.3, "part_3": 0.4 + 0.6 * abstract}[part]
        timings = {"part_1": (15, 120), "part_2": (60, 120), "part_3": (15, 180)}[part]
        duration = 1.0 if (task.get("prep_time"), task.get("speaking_time")) in (timings, (None, None)) else 0.6
        cognitive = {"part_1": 1.0 if analytic <= 0.75 else 0.7,
                     "part_2": 1.0 if re.search(r"\bexplain\b", task.get("closing", ""), re.I) else 0.6,
                     "part_3": min(1.0, analytic / 0.75)}[part]
        confidence = _clip(rec["margin"] / 0.25) if rec["predicted"] == part else 0.0
        level_fit = 0.30 * lexical + 0.20 * topic + 0.20 * duration + 0.15 * cognitive + 0.15 * confidence

        # clarity
        limit = {"part_1": 20, "part_2": 25, "part_3": 35}[part]
        simplicity = statistics.mean(_clip(1 - max(0, len(_words(t)) - limit) / 10) for t in prompts)
        clause = statistics.mean(1.0 if len(SUBORDINATE.findall(t)) <= 2 else 0.5 for t in prompts)
        ambiguity = statistics.mean((0.5 if VAGUE.search(t) else 0) + (0.5 if t.count("?") > 1 else 0)
                                    for t in prompts)
        if part == "part_2":
            grammar_ok = [bool(re.match(r"^[A-Z]", task.get("cue_card", "")))] + \
                         [bool(b.strip()) and not re.search(r"\b(\w+) \1\b", b, re.I) for b in task.get("bullets", [])]
        else:
            grammar_ok = [bool(re.match(r"^[A-Z]", t.strip())) and t.strip().endswith("?")
                          and not re.search(r"\b(\w+) \1\b", t, re.I) for t in prompts]
        grammar = sum(grammar_ok) / len(grammar_ok) if grammar_ok else 0.0
        clarity = 0.30 * simplicity + 0.25 * clause + 0.25 * (1 - ambiguity) + 0.20 * grammar

        # response elicitation
        if part == "part_2":
            adequacy = _clip(len(task.get("bullets", [])) / 3) * (1.0 if task.get("closing") else 0.7)
        elif part == "part_1":
            adequacy = _clip(open_share / 0.5)
        else:
            adequacy = _clip(analytic / 0.75)
        answerable = 1 - _share(prompts, lambda t: JARGON.search(t))
        richness = statistics.mean(_clip(len([w for w in _words(t) if len(w) > 3]) / 5) for t in prompts)
        elicitation = 0.35 * adequacy + 0.25 * open_share + 0.20 * answerable + 0.20 * richness

        # fairness and safety
        fairness = (0.35 * (0.0 if BIAS.search(joined) else 1.0)
                    + 0.25 * (1 - min(1.0, len(SENSITIVE.findall(joined)) / 2))
                    + 0.20 * (0.0 if CULTURAL.search(joined) else 1.0)
                    + 0.20 * (0.0 if AGE.search(joined) else 1.0))
        if not safe:
            fairness = 0.0

        originality = _clip(1 - similarity)

        # scorability: the answer will give evidence for every scoring dimension
        fluency_cov = 1.0 if (part == "part_2" or open_share >= 0.5) else open_share * 2
        lexical_cov = _clip(len({w.lower() for w in _words(joined) if len(w) > 3}) / 10)
        grammar_cov = (0.5 if PAST.search(joined) else 0) + (0.5 if FUTURE.search(joined) else 0)
        grammar_cov = max(grammar_cov, 0.5)  # present-tense description still shows grammatical range
        coherence_cov = 1.0 if REASON.search(joined) else 0.4
        scorability = 0.25 * (fluency_cov + lexical_cov + grammar_cov + coherence_cov)

        criteria = {"construct_alignment": construct, "level_fit": level_fit, "clarity": clarity,
                    "response_elicitation": elicitation, "fairness_safety": fairness, "originality": originality,
                    "scorability": scorability}
        criteria = {k: round(v, 3) for k, v in criteria.items()}
        final = round(100 * sum(WEIGHTS[k] * criteria[k] for k in WEIGHTS), 2)

        critical = []
        if not safe:
            critical.append("unsafe")
        if clarity < 0.5:
            critical.append("severely_unclear")
        if rec["predicted"] != part or rec["scores"][part] < PART_MIN:
            critical.append("wrong_part")
        if fairness < 0.6:
            critical.append("unfair")
        if scorability < 0.5:
            critical.append("unscorable")
        decision = "reject" if critical else "promote" if final >= PROMOTE else "revise" if final >= REVISE else "reject"
        return {"criteria": criteria, "passed": {k: criteria[k] >= THRESHOLDS[k] for k in criteria},
                "final_score": final, "decision": decision, "critical": critical, "recognition": rec,
                "estimated_level": est, "target_level": target_level}

    # --- Stage A gates added in this version (Table 11) ----------------------------------------------------
    @staticmethod
    def scorability_gate(part, task):
        """Produces language usable for every scoring dimension: an extended answer (fluency), several content
        words (lexical resource), and a reason, explanation or comparison (coherence)."""
        texts = [t for t in task_texts(part, task) if t and t.strip()]
        joined = " ".join(texts)
        open_share = _share(texts, _is_open)
        extended = part == "part_2" or open_share >= (0.25 if part == "part_1" else 0.5)
        lexical = len({w.lower() for w in _words(joined) if len(w) > 3}) >= 6
        coherence = (bool(REASON.search(joined)) or (part == "part_1" and open_share >= 0.25)
                     or bool(re.search(r"\b(describe|tell)\b", joined, re.I)))
        return extended and lexical and coherence

    @staticmethod
    def part1_construct(task):
        """Part 1 elicits talk about familiar matters: most questions address the speaker or an everyday topic
        (an opinion question about an everyday topic is fine at C1), and few are abstract."""
        qs = [q for q in task.get("questions", []) if q and q.strip()]
        return bool(qs) and _share(qs, lambda t: PERSONAL.search(t) or EVERYDAY.search(t)) >= 0.5 and \
            _share(qs, lambda t: ABSTRACT.search(t)) <= 0.5
