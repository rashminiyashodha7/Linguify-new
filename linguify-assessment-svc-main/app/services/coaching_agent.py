"""Delivery coaching for one answer: corrections, a model answer, vocabulary and a delivery profile.

The language model proposes; the rules decide what the learner sees ("rules before inference"):
  - every correction must quote words that really occur in the transcript, or it is dropped;
  - a correction that touches a word Whisper was unsure of is marked as a possible recognition error, not a
    learner error (the learner may have said it correctly);
  - every vocabulary item must occur in its own example sentence, or it is dropped;
  - the delivery profile (confidence, relevance, accuracy, meaning, situational usage) is computed from the
    measured speech and the verified corrections, not written by the model.
Everything dropped is counted in "verification", so the share of model output that failed the checks is part
of the research record (tools/research/correction_review.py validates the rest against teachers).

Not part of the score: the band comes from the assessor only.
"""
import difflib
import re

from app.services.llm import generate_json, fenced, DATA_NOTICE
from app.services import model_answer_check
from app.services.transcription_service import LOW_CONFIDENCE

COACHING_VERSION = "coach-2026.11"
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
TYPES = ("grammar", "word_choice", "collocation", "vocabulary", "appropriacy", "register", "coherence")
ACCURACY_TYPES = ("grammar", "word_choice", "collocation", "vocabulary")
SITUATION_TYPES = ("appropriacy", "register")
MAX_SPAN_WORDS = 25
FILLERS = {"um", "umm", "uh", "uhh", "er", "erm", "ah", "hmm", "mm"}
TOKEN = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z]+)?")
MODEL_LENGTH = {"part_1": "2-3 sentences for each question, answering the questions in order",
                "part_2": "a 200-250 word long turn that covers every bullet point and the closing question",
                "part_3": "3-4 sentences for each question, giving a view, a reason and an example"}


def _tokens(text):
    return [(m.group(0).lower(), m.start(), m.end()) for m in TOKEN.finditer(text or "")]


def _norm(text):
    return [t for t, _, _ in _tokens(text)]


def locate(original, tokens, taken):
    """Character span of `original` in the transcript (whole-word match, case and punctuation ignored, fillers
    skipped), not overlapping spans already taken. Returns (start_token, end_token) or None."""
    want = [w for w in _norm(original) if w not in FILLERS]
    if not want or len(want) > MAX_SPAN_WORDS:
        return None
    words = [(i, t) for i, (t, _, _) in enumerate(tokens) if t not in FILLERS]
    seq = [t for _, t in words]
    n = len(want)
    for k in range(len(seq) - n + 1):
        if seq[k:k + n] == want:
            a, b = words[k][0], words[k + n - 1][0]
            if not any(a <= y and x <= b for x, y in taken):
                return a, b
    return None


def word_confidence(tokens, asr_words):
    """Whisper's confidence for each transcript token. The transcript and the word list come from the same
    decoding, but punctuation and spacing differ, so the two token sequences are aligned first."""
    asr_tokens, probs = [], []
    for w in asr_words or []:
        for t, _, _ in _tokens(w.get("word", "")):
            asr_tokens.append(t)
            probs.append(w.get("probability"))
    conf = [None] * len(tokens)
    sm = difflib.SequenceMatcher(None, [t for t, _, _ in tokens], asr_tokens, autojunk=False)
    for a, b, size in sm.get_matching_blocks():
        for k in range(size):
            conf[a + k] = probs[b + k]
    return conf


SITUATIONS = {
    "workplace": ("The situation is a job interview or a discussion at work: the right register is polite and "
                  "neutral-professional, so slang, very casual phrases and over-familiar language are register or "
                  "appropriacy corrections, and the model answer sounds like a strong interview answer."),
}


def build_prompt(transcript, question, part, pathway, target_level, unsure, situation=None):
    model_level = model_level_for(target_level)
    return "\n\n".join([
        f"You are an English speaking coach for a {pathway} learner. The questions were aimed at CEFR "
        f"{target_level or 'B1'}. Coach the learner's delivery: speaking with confidence, staying relevant, "
        "accuracy, saying what they mean, and using language that fits the situation."
        + (" " + SITUATIONS[situation] if situation in SITUATIONS else ""),
        DATA_NOTICE,
        "Question or task (" + part.replace("_", " ") + "):\n" + fenced("QUESTION", question),
        "Transcript (from speech recognition):\n" + fenced("TRANSCRIPT", transcript),
        ("The speech recogniser was unsure of these words, so they may not be what the learner said: "
         + ", ".join(f'"{w}"' for w in unsure[:30]) + ".") if unsure else "",
        f"""Return JSON:
{{"corrections": [{{"original": "the learner's exact words, copied from the transcript (2-12 words)",
                    "corrected": "the corrected version",
                    "type": one of {list(TYPES)},
                    "meaning_impact": true if the error changes or hides what the learner meant,
                    "explanation": "one short sentence a learner understands"}}],
  "unanswered": ["any question in the task that the answer did not address"],
  "model_answer": "{MODEL_LENGTH[part]}, at CEFR {model_level}, natural spoken English",
  "vocabulary": [{{"item": "a useful word or phrase from your model answer that the learner did not use",
                   "meaning": "simple definition", "example": "a new example sentence that contains the item",
                   "situation": "when it fits: formal or informal, and in what kind of situation"}}]}}
Rules: at most 8 corrections, the most important first; copy "original" exactly from the transcript; do not
correct hesitations (um, uh), repetitions or self-corrections, which are fluency, not errors; never correct
spelling, capital letters or punctuation, which come from the speech recogniser, not the speaker; correct a word
the recogniser was unsure of only when the grammar around it is clearly wrong. Use "appropriacy" or
"register" when the words are correct English but wrong for the situation (too informal, too formal, wrong
politeness). Give exactly 5 vocabulary items. Write explanations, meanings and situations in simple English."""])


def written_only(orig, fix):
    """True when a correction changes only what speech cannot show: capital letters, punctuation, or the
    spelling of a name (a capitalised word written differently, e.g. "Blighton" -> "Blyton")."""
    a, b = orig.split(), fix.split()
    if [w.lower().strip(".,;:!?\"'") for w in a] == [w.lower().strip(".,;:!?\"'") for w in b]:
        return True
    if len(a) != len(b):
        return False
    changed = [(x, y) for x, y in zip(a, b) if x.lower() != y.lower()]
    return bool(changed) and all(y[:1].isupper() and difflib.SequenceMatcher(None, x.lower(), y.lower()).ratio() >= 0.7
                                 for x, y in changed)


def model_level_for(target_level):
    return LEVELS[min(len(LEVELS) - 1, LEVELS.index(target_level) + 1)] if target_level in LEVELS else "B2"


def checked_model_answer(proposed, question, part, target_level):
    """Apply the model-answer rubric; if the answer fails, ask once for a corrected one with the problems named.
    Returns (text or "", rubric record). A model answer that still fails is withheld, never shown."""
    level = model_level_for(target_level)
    first = model_answer_check.check(proposed, question, part, level)
    if first["passed"]:
        return first.pop("text"), {**first, "attempts": 1}
    try:
        data = generate_json("\n\n".join([
            "Rewrite this model answer for an English speaking test so that it passes the checks below.",
            DATA_NOTICE,
            "Question or task (" + part.replace("_", " ") + "):\n" + fenced("QUESTION", question),
            "Current model answer:\n" + fenced("ANSWER", first["text"] or "(empty)"),
            "Problems found: " + "; ".join(first["issues"]) + ".",
            f"""Return JSON: {{"model_answer": "{MODEL_LENGTH[part]}, at CEFR {level}, natural spoken English"}}
Rules: answer every question or cue-card point in order; plain sentences as a speaker would say them (no headings,
lists, numbering or markdown); no placeholders; never mention being an AI."""]), temperature=0.3, role="coaching")
        retry = str((data or {}).get("model_answer", "")).strip() if isinstance(data, dict) else ""
    except Exception as e:
        print(f"MODEL ANSWER REPAIR FAILED: {e}")
        retry = ""
    second = model_answer_check.check(retry, question, part, level) if retry else None
    if second and second["passed"]:
        return second.pop("text"), {**second, "attempts": 2, "first_issues": first["issues"]}
    last = second or first
    last.pop("text", None)
    return "", {**last, "attempts": 2 if retry else 1, "withheld": True, "first_issues": first["issues"]}


def coach(transcript, asr_words, question, part, pathway, target_level=None, situation=None):
    """One coaching call, then the checks. Returns the coaching record (without the delivery profile, which
    needs the assessor's relevance decision; see delivery_profile)."""
    tokens = _tokens(transcript)
    conf = word_confidence(tokens, asr_words)
    unsure = [tokens[i][0] for i, p in enumerate(conf) if p is not None and p < LOW_CONFIDENCE]
    try:
        data = generate_json(build_prompt(transcript, question, part, pathway, target_level, unsure, situation),
                             temperature=0.2, role="coaching")
    except Exception as e:
        print(f"COACHING FAILED: {e}")
        return None
    if not isinstance(data, dict):
        return None

    corrections, dropped, taken = [], {"not_in_transcript": 0, "no_change": 0, "bad_type": 0, "written_only": 0}, []
    for c in (data.get("corrections") or [])[:12]:
        if not isinstance(c, dict):
            continue
        orig, fix = str(c.get("original", "")).strip(), str(c.get("corrected", "")).strip()
        if not orig or not fix or _norm(orig) == _norm(fix):
            dropped["no_change" if _norm(orig) != _norm(fix) or orig == fix else "written_only"] += 1
            continue
        if written_only(orig, fix):
            dropped["written_only"] += 1
            continue
        ctype = str(c.get("type", "")).strip().lower().replace(" ", "_")
        if ctype not in TYPES:
            dropped["bad_type"] += 1
            ctype = "grammar"
        span = locate(orig, tokens, taken)
        if span is None:
            dropped["not_in_transcript"] += 1
            continue
        taken.append(span)
        a, b = span
        probs = [p for p in conf[a:b + 1] if p is not None]
        low = [tokens[i][0] for i in range(a, b + 1) if conf[i] is not None and conf[i] < LOW_CONFIDENCE]
        corrections.append({
            "original": transcript[tokens[a][1]:tokens[b][2]], "corrected": fix, "type": ctype,
            "meaning_impact": bool(c.get("meaning_impact")), "explanation": str(c.get("explanation", ""))[:300],
            "start": tokens[a][1], "end": tokens[b][2],
            "asr_uncertain": bool(low), "unsure_words": low,
            "min_word_confidence": round(min(probs), 3) if probs else None})
        if len(corrections) >= 8:
            break
    corrections.sort(key=lambda c: c["start"])

    vocab, vocab_dropped = [], 0
    said = set(_norm(transcript))
    model_answer, model_answer_rubric = checked_model_answer(str(data.get("model_answer", "")).strip(), question,
                                                             part, target_level)
    for v in (data.get("vocabulary") or [])[:8]:
        if not isinstance(v, dict):
            continue
        item, example = str(v.get("item", "")).strip(), str(v.get("example", "")).strip()
        # the item must appear in its example (allowing inflection: each word's first letters)
        stems = [w[:max(3, len(w) - 3)] for w in _norm(item)]
        ex = _norm(example)
        if not item or not stems or not all(any(t.startswith(s) for t in ex) for s in stems):
            vocab_dropped += 1
            continue
        vocab.append({"item": item, "meaning": str(v.get("meaning", ""))[:200], "example": example[:300],
                      "situation": str(v.get("situation", ""))[:200],
                      "used_by_learner": all(w in said for w in _norm(item)),
                      "in_model_answer": " ".join(_norm(item)) in " ".join(_norm(model_answer))})
        if len(vocab) >= 5:
            break

    return {
        "version": COACHING_VERSION,
        "corrections": corrections,
        "segments": segments(transcript, tokens, conf, corrections),
        "unanswered": [str(u)[:200] for u in (data.get("unanswered") or []) if str(u).strip()][:4],
        "model_answer": model_answer[:2500],
        "model_answer_level": model_level_for(target_level),
        "model_answer_words": len(_norm(model_answer)),
        "model_answer_check": model_answer_rubric,
        "vocabulary": vocab,
        "verification": {"corrections_proposed": len(data.get("corrections") or []),
                         "corrections_kept": len(corrections), "dropped": dropped,
                         "asr_uncertain": sum(c["asr_uncertain"] for c in corrections),
                         "vocabulary_proposed": len(data.get("vocabulary") or []),
                         "vocabulary_kept": len(vocab), "vocabulary_dropped": vocab_dropped,
                         "unsure_words_in_transcript": len(unsure), "low_confidence_threshold": LOW_CONFIDENCE},
    }


def segments(transcript, tokens, conf, corrections):
    """The transcript cut into pieces for display: plain text, a verified error (with its correction) or a
    word the recogniser was unsure of."""
    out, pos = [], 0
    marks = [(c["start"], c["end"], "error", i) for i, c in enumerate(corrections)]
    inside = lambda s, e: any(a <= s and e <= b for a, b, _, _ in marks)  # noqa: E731
    marks += [(s, e, "unclear", None) for (t, s, e), p in zip(tokens, conf)
              if p is not None and p < LOW_CONFIDENCE and not inside(s, e)]
    for s, e, kind, idx in sorted(marks):
        if s < pos:
            continue
        if s > pos:
            out.append({"text": transcript[pos:s], "kind": "plain"})
        out.append({"text": transcript[s:e], "kind": kind, **({"correction": idx} if idx is not None else {})})
        pos = e
    if pos < len(transcript):
        out.append({"text": transcript[pos:], "kind": "plain"})
    return out


def _status(value, good, fair, lower_is_better=True):
    if value is None:
        return "not_measured"
    if lower_is_better:
        return "good" if value <= good else "developing" if value <= fair else "focus"
    return "good" if value >= good else "developing" if value >= fair else "focus"


def delivery_profile(coaching, metrics, on_topic=True):
    """Five delivery indicators from measured evidence (rules, not the model). The thresholds are practical
    teaching thresholds, not validated cut scores; they are reported with their evidence so that a teacher
    study (correction_review.py) can test them. Not part of the score."""
    m = metrics or {}
    words = m.get("word_count") or 0
    minutes = (m.get("speaking_seconds") or 0) / 60
    corr = [c for c in (coaching or {}).get("corrections", []) if not c.get("asr_uncertain")]
    fpm = round(m.get("filled_pauses", 0) / minutes, 1) if minutes else None
    rate = m.get("speech_rate_wpm") or None
    ppm = m.get("pauses_per_minute")
    conf_parts = [_status(rate, 110, 80, lower_is_better=False), _status(ppm, 8, 14), _status(fpm, 3, 6)]
    measured = [s for s in conf_parts if s != "not_measured"]
    order = ["focus", "developing", "good"]
    confidence = min(measured, key=order.index) if measured else "not_measured"
    acc_errors = sum(c["type"] in ACCURACY_TYPES for c in corr)
    per100 = round(acc_errors / words * 100, 1) if words else None
    meaning = sum(bool(c.get("meaning_impact")) for c in corr)
    situational = sum(c["type"] in SITUATION_TYPES for c in corr)
    unanswered = len((coaching or {}).get("unanswered", []))
    relevance = "focus" if not on_topic else "developing" if unanswered else "good"
    return [
        {"name": "confidence", "status": confidence,
         "evidence": {"speech_rate_wpm": rate, "pauses_per_minute": ppm, "fillers_per_minute": fpm}},
        {"name": "relevance", "status": relevance,
         "evidence": {"on_topic": bool(on_topic), "questions_not_addressed": unanswered}},
        {"name": "accuracy", "status": _status(per100, 3, 8),
         "evidence": {"errors": acc_errors, "errors_per_100_words": per100}},
        {"name": "meaning", "status": "good" if meaning == 0 else "developing" if meaning <= 2 else "focus",
         "evidence": {"errors_that_change_meaning": meaning}},
        {"name": "situational_usage", "status": "good" if situational == 0 else "developing" if situational == 1
         else "focus", "evidence": {"register_or_appropriacy_errors": situational}},
    ]
