"""deterministic, rule-based speaking measures (thesis Section 3.6.2, "rules before inference").

- MTLD lexical diversity (McCarthy and Jarvis), length-independent unlike a raw type-token ratio
- speech rate (words per minute over the speaking time) and articulation rate (excluding pauses)
- silent pauses of 0.5 s or more between words, and filled pauses (um, uh, er, ...)
- response-length fit against the part's speaking time
"""
import re

FILLERS = {"um", "umm", "uh", "uhh", "er", "erm", "ah", "hmm", "mm"}
PAUSE_S = 0.5
EXPECTED_SECONDS = {"part_1": 60, "part_2": 90, "part_3": 90}  # minimum useful amount of speech per part


def _tokens(text):
    return re.findall(r"[a-z']+", text.lower())


def _mtld_pass(tokens, threshold=0.72):
    factors, types, count = 0.0, set(), 0
    for t in tokens:
        count += 1
        types.add(t)
        if len(types) / count <= threshold:
            factors += 1
            types, count = set(), 0
    if count:
        ttr = len(types) / count
        factors += (1 - ttr) / (1 - threshold) if ttr < 1 else 0
    return len(tokens) / factors if factors else float(len(tokens))


def mtld(tokens):
    if len(tokens) < 10:
        return None
    return round((_mtld_pass(tokens) + _mtld_pass(tokens[::-1])) / 2, 1)


def compute(transcript, words, part):
    tokens = [t for t in _tokens(transcript) if t not in FILLERS]
    fillers = sum(1 for t in _tokens(transcript) if t in FILLERS)
    m = {"word_count": len(tokens), "filled_pauses": fillers, "mtld": mtld(tokens)}
    if words:
        start, end = words[0]["start"], words[-1]["end"]
        speaking = max(end - start, 0.1)
        gaps = [b["start"] - a["end"] for a, b in zip(words, words[1:])]
        pauses = [g for g in gaps if g >= PAUSE_S]
        phonation = max(speaking - sum(pauses), 0.1)
        m.update({
            "speaking_seconds": round(speaking, 1),
            "speech_rate_wpm": round(len(tokens) / speaking * 60, 1),
            "articulation_rate_wpm": round(len(tokens) / phonation * 60, 1),
            "silent_pauses": len(pauses),
            "mean_pause_s": round(sum(pauses) / len(pauses), 2) if pauses else 0.0,
            "pauses_per_minute": round(len(pauses) / speaking * 60, 1),
        })
    else:
        m.update({"speaking_seconds": 0.0, "speech_rate_wpm": 0.0, "silent_pauses": 0})
    m["length_fit"] = round(min(1.0, m["speaking_seconds"] / EXPECTED_SECONDS.get(part, 60)), 2)
    return m


def score_cap(metrics, pathway):
    """Upper limit on the score when there is too little speech to show higher-level ability."""
    words, fit = metrics["word_count"], metrics["length_fit"]
    if not metrics.get("speaking_seconds"):
        # no word timings (speech recognition returned none, or a text-only research run): the speaking time
        # is unknown, not zero, so only the number of words can limit the score
        fit = 1.0
    ielts = "IELTS" in str(pathway).upper()
    if words < 15 or fit < 0.15:
        return 3.0 if ielts else 20.0
    if words < 40 or fit < 0.35:
        return 5.0 if ielts else 45.0
    return 9.0 if ielts else 100.0
