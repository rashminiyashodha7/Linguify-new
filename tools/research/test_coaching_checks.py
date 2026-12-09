"""Tests of the coaching checks with a scripted model reply (no API call).

Proves that the rules, not the language model, decide what the learner sees:
  - a correction whose "original" words are not in the transcript (a hallucination) is dropped;
  - a "correction" identical to the original is dropped;
  - a correction over a word Whisper was unsure of is marked as a possible recognition error;
  - a vocabulary item that is not in its own example sentence is dropped;
  - the red/green display segments rebuild the transcript exactly;
  - the delivery profile is computed from the measures and the verified corrections.

usage (from "Linguify new"):
  linguify-assessment-svc-main\\.venv\\Scripts\\python.exe tools\\research\\test_coaching_checks.py
"""
import os
import sys

SVC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-assessment-svc-main")
sys.path.insert(0, os.path.abspath(SVC))
from app.services import coaching_agent as ca  # noqa: E402

TRANSCRIPT = ("Um, I am living in Colombo since five years. My hometown is very beautiful and peoples are "
              "friendly. Hey, what's up, I wanna say the food is awesome.")
# Whisper's words with confidences; "Colombo" is uncertain
WORDS = [{"word": w, "probability": 0.3 if w.startswith("Colombo") else 0.95}
         for w in TRANSCRIPT.replace(",", "").split()]
REPLY = {
    "corrections": [
        {"original": "I am living in Colombo since five years", "corrected": "I have lived in Colombo for five years",
         "type": "grammar", "meaning_impact": False, "explanation": "Use the present perfect with 'for'."},
        {"original": "peoples are friendly", "corrected": "people are friendly", "type": "grammar",
         "meaning_impact": False, "explanation": "'People' is already plural."},
        {"original": "my city has many temples", "corrected": "my city has a lot of temples", "type": "word_choice",
         "meaning_impact": False, "explanation": "invented: not in the transcript"},
        {"original": "the food is awesome", "corrected": "the food is awesome", "type": "vocabulary",
         "meaning_impact": False, "explanation": "no change"},
        {"original": "Hey, what's up", "corrected": "Well", "type": "register", "meaning_impact": False,
         "explanation": "Too informal for a speaking test."},
        {"original": "my hometown is very beautiful", "corrected": "My hometown is very beautiful.", "type": "grammar",
         "meaning_impact": False, "explanation": "capital letter and full stop only"},
    ],
    "unanswered": [],
    "model_answer": "I have lived in Colombo for five years. It is a vibrant city and the locals are welcoming.",
    "vocabulary": [
        {"item": "vibrant", "meaning": "full of life", "example": "The market is vibrant in the morning.",
         "situation": "neutral; describing places"},
        {"item": "welcoming", "meaning": "friendly to visitors", "example": "My neighbours are very kind.",
         "situation": "neutral"},
    ],
}
ca.generate_json = lambda *a, **k: REPLY  # scripted reply instead of the model

out = ca.coach(TRANSCRIPT, WORDS, "Where do you live? | Do you like your hometown?", "part_1", "IELTS", "B1")
RESULTS = []


def check(name, cond, detail=""):
    RESULTS.append((name, bool(cond), detail))


kept = [c["original"] for c in out["corrections"]]
check("invented correction (not in the transcript) is dropped", "my city has many temples" not in kept, str(kept))
check("no-change correction is dropped", out["verification"]["dropped"]["no_change"] == 1)
check("capitalisation / punctuation-only correction is dropped (speech has no capitals)",
      out["verification"]["dropped"]["written_only"] == 1, str(out["verification"]["dropped"]))
check("a name spelled differently is not a learner error",
      ca.written_only("Enid Blighton", "Enid Blyton") and not ca.written_only("peoples are", "people are"))
check("three real corrections are kept", len(kept) == 3, str(kept))
first = out["corrections"][0]
check("correction over an uncertain word is marked as a possible recognition error",
      first["asr_uncertain"] and first["unsure_words"] == ["colombo"], str(first["unsure_words"]))
check("span points at the learner's exact words", TRANSCRIPT[first["start"]:first["end"]] == first["original"])
check("register correction keeps its type", any(c["type"] == "register" for c in out["corrections"]))
check("vocabulary item missing from its example is dropped",
      [v["item"] for v in out["vocabulary"]] == ["vibrant"] and out["verification"]["vocabulary_dropped"] == 1)
check("vocabulary item found in the model answer", out["vocabulary"][0]["in_model_answer"])
check("display segments rebuild the transcript exactly", "".join(s["text"] for s in out["segments"]) == TRANSCRIPT)
check("errors are segments of kind 'error' with their correction index",
      [s["correction"] for s in out["segments"] if s["kind"] == "error"] == [0, 1, 2])
check("model answer one level above the target (B1 -> B2)", out["model_answer_level"] == "B2")

metrics = {"word_count": 27, "speaking_seconds": 20, "filled_pauses": 1, "speech_rate_wpm": 81,
           "pauses_per_minute": 9}
profile = {d["name"]: d for d in ca.delivery_profile(out, metrics, on_topic=True)}
check("accuracy counts only verified, certain errors (1 of 2 grammar errors is ASR-uncertain)",
      profile["accuracy"]["evidence"]["errors"] == 1, str(profile["accuracy"]))
check("situational usage flags the register error", profile["situational_usage"]["status"] == "developing")
check("confidence from speech rate, pauses and fillers", profile["confidence"]["status"] == "developing",
      str(profile["confidence"]["evidence"]))
check("off-topic answer gives relevance 'focus'",
      {d["name"]: d for d in ca.delivery_profile(out, metrics, on_topic=False)}["relevance"]["status"] == "focus")

w = max(len(n) for n, _, _ in RESULTS)
for name, ok, detail in RESULTS:
    print(f"{'PASS' if ok else 'FAIL'}  {name:<{w}}  {detail}")
failed = [n for n, ok, _ in RESULTS if not ok]
print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} coaching checks passed ({ca.COACHING_VERSION})")
sys.exit(1 if failed else 0)
