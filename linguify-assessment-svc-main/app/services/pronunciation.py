"""Pronunciation estimate, tolerant of Sri Lankan English (rule-based, no language model).

What it measures (IELTS Pronunciation descriptors: how easily the listener understands, not how "native" the accent
sounds; band 8: "is easy to understand throughout; L1 accent has minimal effect on intelligibility"):

1. Intelligibility (45%): how confidently the speech recogniser understood each word (Whisper word probability),
   calibrated against Sri Lankan speakers rather than native speakers (SLE_BASELINE).
2. Clarity (25%): the share of words that were hard to recognise.
3. Pace control (15%): articulation rate within a range listeners follow easily (too fast blurs words).
4. Stress and intonation (15%): variation in loudness between words. A flat, monotone delivery is harder to follow.
   Syllable-timed rhythm is a normal feature of Sri Lankan English, so rhythm itself is never penalised.

Sri Lankan accent adjustment. Features that are typical of Sri Lankan English and do not stop a listener from
understanding are not counted as errors (Gunesekera 2005, The Postcolonial Identity of Sri Lankan English; Meyler
2007, A Dictionary of Sri Lankan English; Jenkins 2000, Lingua Franca Core):
  - /v/ and /w/ sound alike ("very", "wine")                      - "th" said as a dental t or d ("think", "this")
  - /z/ said as /s/ ("zoo", "is")                                  - /f/ close to /p/ ("coffee") for some speakers
  - /ʃ/ close to /s/ ("she")                                       - a short vowel before s + consonant ("school")
  - /æ/ and /e/ close together ("bad", "bed")
A word with one of these patterns that the recogniser was unsure of is only half counted against the speaker
(ACCENT_DISCOUNT), and the result says which sounds were treated as accent, so the learner is not told to "fix"
their accent.

Limits (shown with the result): it estimates from recognition confidence and loudness, not from a phonetic model;
noise and the microphone also lower recognition confidence; it is indicative until compared with teacher
pronunciation ratings, so by default it is shown beside the score and not counted in the overall score
(PRONUNCIATION_IN_OVERALL=on counts it, as the IELTS overall band does).
"""
import math
import os
import re

VERSION = "pron-1.0-sle"
MIN_WORDS = 10
LOW = 0.5                      # a word the recogniser was unsure of
# mean word confidence of clear Sri Lankan speakers on the default Whisper model (calibration point for "1.0");
# a native-speaker baseline (about 0.92) would penalise the accent itself. Override after local calibration.
SLE_BASELINE = float(os.getenv("PRON_SLE_BASELINE", "0.84"))
FLOOR = float(os.getenv("PRON_FLOOR", "0.50"))   # mean confidence at which intelligibility is 0
ACCENT_DISCOUNT = 0.5          # share of the doubt removed for a word with a Sri Lankan English feature
IN_OVERALL = os.getenv("PRONUNCIATION_IN_OVERALL", "off").lower() in ("1", "on", "true", "yes")
WEIGHTS = {"intelligibility": 0.45, "clarity": 0.25, "pace": 0.15, "stress": 0.15}
FILLERS = {"um", "umm", "uh", "uhh", "er", "erm", "ah", "hmm", "mm"}

# spelling patterns of the Sri Lankan English features listed above: (id, regex on the lower-case word)
SLE_FEATURES = (
    ("v_w", re.compile(r"[vw]")),
    ("th", re.compile(r"th")),
    ("z_s", re.compile(r"z|[^s]s$")),
    ("f_p", re.compile(r"f|ph")),
    ("sh_s", re.compile(r"sh|ti(?:on|al)|ci(?:al|ous)")),
    ("s_cluster", re.compile(r"^s[ckpt]")),
    ("ae_e", re.compile(r"[bcdfghjklmnprstvw]a[bcdgkmnpt](?:$|[^aeiouy])")),
)
FEATURE_LABEL = {"v_w": "v / w", "th": "th", "z_s": "z / s", "f_p": "f / p", "sh_s": "sh / s",
                 "s_cluster": "s + consonant at the start", "ae_e": "a / e vowels"}


def _clip(x):
    return max(0.0, min(1.0, x))


def accent_features(word):
    w = re.sub(r"[^a-z']", "", str(word).lower())
    return [fid for fid, rx in SLE_FEATURES if rx.search(w)]


def _stress_score(words):
    """Variation of loudness (dB) between content words: a coefficient-of-variation style measure."""
    levels = [w["db"] for w in words if w.get("db") is not None and len(w.get("word", "")) > 3]
    if len(levels) < 8:
        return None, None
    mean = sum(levels) / len(levels)
    sd = math.sqrt(sum((x - mean) ** 2 for x in levels) / len(levels))
    # about 2 dB of variation sounds flat, 6 dB or more sounds naturally stressed
    return _clip((sd - 2.0) / 4.0) * 0.6 + 0.4, round(sd, 2)


def _pace_score(metrics):
    rate = (metrics or {}).get("articulation_rate_wpm")
    if not rate:
        return None
    if 100 <= rate <= 190:
        return 1.0
    if rate < 100:
        return _clip(0.4 + (rate - 60) / 40 * 0.6)
    return _clip(1.0 - (rate - 190) / 60 * 0.6)


def assess(words, metrics, pathway, score_cap=None):
    """Returns the pronunciation estimate on the learner's scale, its parts and short advice, or None when there
    is too little speech."""
    words = [w for w in (words or []) if w.get("word") and re.sub(r"[^a-z']", "", w["word"].lower()) not in FILLERS]
    if len(words) < MIN_WORDS:
        return None
    adjusted, unclear, tolerated = [], [], {}
    for w in words:
        p = float(w.get("probability") or 0.0)
        feats = accent_features(w["word"]) if p < LOW else []
        if feats:
            p = p + (1 - p) * ACCENT_DISCOUNT
            for f in feats:
                tolerated[f] = tolerated.get(f, 0) + 1
        adjusted.append(p)
        if p < LOW:
            unclear.append(w["word"].strip(" ,.?!"))
    mean = sum(adjusted) / len(adjusted)
    parts = {
        "intelligibility": _clip((mean - FLOOR) / (SLE_BASELINE - FLOOR)),
        "clarity": _clip(1 - (len(unclear) / len(adjusted)) / 0.25),
    }
    pace = _pace_score(metrics)
    stress, loud_sd = _stress_score(words)
    if pace is not None:
        parts["pace"] = pace
    if stress is not None:
        parts["stress"] = stress
    weight = sum(WEIGHTS[k] for k in parts)
    combined = sum(WEIGHTS[k] * v for k, v in parts.items()) / weight

    ielts = "IELTS" in str(pathway).upper()
    if ielts:
        raw = 2.0 + 7.0 * combined
        score = math.floor(raw * 2 + 0.5) / 2
    else:
        score = round(10 + 90 * combined, 1)
    if score_cap is not None:
        score = min(score, score_cap)

    advice = []
    if parts["clarity"] < 0.7 and unclear:
        advice.append("Some words were hard to catch. Say them slowly, opening your mouth a little more, and "
                      "finish the last sound of each word.")
    if pace is not None and pace < 0.8:
        rate = metrics.get("articulation_rate_wpm")
        advice.append("Slow down a little: short pauses between ideas make every word clearer." if rate and rate > 190
                      else "Try to keep speaking in longer groups of words, without a pause after every word.")
    if stress is not None and stress < 0.6:
        advice.append("Your voice stays at one level. Make the important word in each sentence a little louder "
                      "and longer.")
    if not advice:
        advice.append("You were easy to understand. Keep it up by reading aloud for five minutes a day.")

    unique_unclear = list(dict.fromkeys(u for u in unclear if u))[:6]
    return {
        "score": score,
        "scale": "IELTS band" if ielts else "CEFR score (0-100)",
        "label": ("easy to understand" if combined >= 0.8 else "mostly easy to understand" if combined >= 0.6
                  else "sometimes hard to understand" if combined >= 0.4 else "often hard to understand"),
        "components": {k: round(v, 2) for k, v in parts.items()},
        "unclear_words": unique_unclear,
        "accent_tolerated": [{"feature": FEATURE_LABEL[f], "words": n} for f, n in
                             sorted(tolerated.items(), key=lambda x: -x[1])][:4],
        "mean_confidence": round(mean, 3),
        "loudness_variation_db": loud_sd,
        "advice": advice[:3],
        "accent_note": ("A Sri Lankan accent is not an error. Sounds typical of Sri Lankan English (for example "
                        "v and w, or th said as t or d) are not counted against you when you are understood."),
        "in_overall": IN_OVERALL,
        "indicative": True,
        "version": VERSION,
        "note": ("Estimated from how clearly the speech was recognised and from stress and pace. Noise and the "
                 "microphone also affect it. Indicative until compared with teacher ratings."),
    }
