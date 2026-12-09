import requests
import os
import json
import re
import time
import statistics
import difflib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from app.utils.auth_check import internal_headers
from app.services.llm import generate_json, fenced, DATA_NOTICE, MODEL_NAME, PROMPT_VERSION

LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")  # Fix (D03): IPv4 address, no 2 s delay
OUTBOX = os.getenv("SYNC_OUTBOX", "./sync_outbox.jsonl")
# independent assessor runs per answer; their spread is the uncertainty of the score (R5)
RUNS = max(1, int(os.getenv("ASSESSOR_RUNS", "3")))
REVIEW_SPREAD = {"IELTS": 1.0, "CEFR": 10.0}  # runs further apart than this send the answer to teacher review
CRITERIA = ("fluency_coherence", "lexical_resource", "grammar")

# summarised criterion descriptors that bind the assessor to the published scales (thesis 3.6.2).
# Pronunciation cannot be judged from a transcript: it is estimated from the audio by rules (pronunciation.py),
# tolerant of Sri Lankan English, and passed in separately.
IELTS_DESCRIPTORS = """IELTS Speaking criteria, summarised (bands 0-9, half bands allowed):
Fluency and Coherence (FC): 9 speaks fluently, hesitation only to find ideas, fully coherent; 7 speaks at length
without noticeable effort, some hesitation or repetition, uses a range of connectives; 6 willing to speak at length
but loses coherence at times, some repetition or hesitation; 5 keeps going but relies on repetition, self-correction
or slow speech, overuses simple connectives; 4 cannot respond without noticeable pauses, links only simple
sentences; 3 long pauses, limited ability to link; 2 little communication beyond isolated words.
Lexical Resource (LR): 9 full flexibility and precision; 7 flexible vocabulary on varied topics, some less common
and idiomatic items, some inappropriate choices; 6 wide enough to discuss topics at length, meaning clear despite
some inappropriacy; 5 manages familiar and unfamiliar topics with limited flexibility, attempts paraphrase with
mixed success; 4 basic vocabulary for familiar topics only, frequent errors; 3 simple vocabulary for personal
information only.
Grammatical Range and Accuracy (GRA): 9 full range, consistently accurate; 7 range of complex structures with some
flexibility, frequent error-free sentences; 6 mix of simple and complex forms, frequent errors with complex
structures that rarely impede communication; 5 basic forms reasonably accurate, limited complex structures with
errors; 4 basic sentence forms, frequent errors; 3 attempts basic forms with limited success.
An answer that does not address the question, or is memorised, cannot score above band 4 on FC."""

CEFR_DESCRIPTORS = """CEFR spoken production and interaction, summarised (score 0-100; A1 <20, A2 20-39, B1 40-54,
B2 55-69, C1 70-84, C2 85-100):
A1 isolated phrases about self, long pauses. A2 short simple sentences on familiar matters, linked with and/but/
because. B1 connected speech on familiar topics, can give reasons and explanations, noticeable pausing. B2 clear,
detailed speech on a wide range of subjects, explains a viewpoint with advantages and disadvantages, few errors that
cause misunderstanding. C1 fluent, spontaneous and well structured, broad vocabulary, consistently high accuracy.
C2 effortless, precise and nuanced, with a logical structure that helps the listener.
Score fluency_coherence, lexical_resource and grammar each on 0-100. An answer that does not address the question
cannot score above 40 on fluency_coherence."""

# Pipeline variants for the ablation study (tools/research): which evidence the assessor receives
FULL = {"descriptors": True, "metrics": True, "syntax": True}


def is_ielts(pathway):
    return 'IELTS' in str(pathway).upper()


def round_half_band(x):
    fraction = x - int(x)
    if fraction < 0.25:
        return float(int(x))
    if fraction < 0.75:
        return int(x) + 0.5
    return float(int(x) + 1)


def band_to_level(band):
    """IELTS band to CEFR level, following thesis Table 3.4."""
    for cut, level in ((8.5, "C2"), (7.0, "C1"), (5.5, "B2"), (4.0, "B1"), (3.0, "A2")):
        if band >= cut:
            return level
    return "A1"


def score_to_level(score):
    for cut, level in ((85, "C2"), (70, "C1"), (55, "B2"), (40, "B1"), (20, "A2")):
        if score >= cut:
            return level
    return "A1"


def _norm(text):
    return " ".join(re.findall(r"[a-z0-9']+", (text or "").lower()))


# double quotes or typographic single quotes; a plain apostrophe is not a quote mark ("don't", "it's")
QUOTE = re.compile(r"[\"“]([^\"“”]{6,200})[\"”]|‘([^‘’]{6,200})’")


def verify_quotes(feedback, transcript):
    """Hallucination guard: every passage the feedback quotes as the learner's words must occur in the
    transcript (allowing small recognition differences). Returns (verified, total, unverified quotes)."""
    said = _norm(transcript)
    quotes = [a or b for a, b in QUOTE.findall(feedback or "")]
    quotes = [q for q in quotes if len(_norm(q).split()) >= 2]
    bad = []
    for q in quotes:
        nq = _norm(q)
        if nq in said:
            continue
        m = difflib.SequenceMatcher(None, said, nq, autojunk=False).find_longest_match(0, len(said), 0, len(nq))
        if m.size / max(1, len(nq)) < 0.85:
            bad.append(q)
    return len(quotes) - len(bad), len(quotes), bad


def build_prompt(pathway, question, transcript, syntax_report, metrics, options=FULL):
    ielts = is_ielts(pathway)
    scale = "0.0 to 9.0 in half bands" if ielts else "0 to 100"
    parts = [f"Acting as a {pathway} speaking examiner, assess one answer.", DATA_NOTICE]
    if options.get("descriptors"):
        parts.append(IELTS_DESCRIPTORS if ielts else CEFR_DESCRIPTORS)
    parts.append("Question or task:\n" + fenced("QUESTION", question or "(not provided)"))
    parts.append("Transcript (from speech recognition):\n" + fenced("TRANSCRIPT", transcript))
    if options.get("syntax") and syntax_report:
        parts.append("Grammar and vocabulary analysis from the syntax agent:\n" + fenced("ANALYSIS", syntax_report))
    if options.get("metrics") and metrics:
        parts.append("Rule-based measures (computed by the system, trust them): " + json.dumps(metrics))
    parts.append(f"""Think step by step against each criterion before deciding, then return JSON:
{{"fluency_coherence": number, "lexical_resource": number, "grammar": number,
  "on_topic": true or false, "feedback": "2-3 sentences quoting the learner's own words in double quotes",
  "weakness": "the single most important area to improve", "next_step": "one concrete practice task"}}
Each criterion score must be on the scale {scale}. Quote only words that really appear in the transcript.""")
    return "\n\n".join(parts)


class AssessorAgent:
    def _one_run(self, prompt, upper):
        for attempt in range(2):  # Fix (D07): an invalid or out-of-range reply is requested once more
            try:
                data = generate_json(prompt, temperature=0, role="assessor")
                crit = [float(data[k]) for k in CRITERIA]
                if all(0 <= c <= upper for c in crit):
                    data["_crit"] = crit
                    return data
            except Exception as e:
                print(f"ASSESSOR OUTPUT REJECTED (attempt {attempt + 1}): {e}")
        return None

    def synthesize(self, syntax_report, pathway, user_id, session_id, transcript="", question="", metrics=None,
                   part=None, score_cap=None, extra_flags=None, evidence=None, options=FULL, runs=RUNS, sync=True,
                   coaching=None, pronunciation=None):
        """Fix (C1): the assessor sees the question, the transcript, the syntax report, the rule-based
        metrics and the pathway descriptors, and returns one score per criterion. It runs several times
        in parallel; the median is the score and the spread its uncertainty (R5)."""
        ielts = is_ielts(pathway)
        upper = 9.0 if ielts else 100.0
        prompt = build_prompt(pathway, question, transcript, syntax_report, metrics, options)
        with ThreadPoolExecutor(max_workers=runs) as pool:
            results = [r for r in pool.map(lambda _: self._one_run(prompt, upper), range(runs)) if r]

        if not results:
            # Not scored: nothing is stored, and the learner is told to retry
            return {"score": None, "feedback": "This answer could not be scored. Please try the part again.",
                    "weakness": "N/A", "scored": False}

        crit = [statistics.median(r["_crit"][i] for r in results) for i in range(3)]
        overall_runs = [sum(r["_crit"]) / 3 for r in results]
        spread = round(max(overall_runs) - min(overall_runs), 2) if len(results) > 1 else None
        pron_score = pronunciation.get("score") if isinstance(pronunciation, dict) else None
        # the pronunciation estimate joins the overall score only when switched on (IELTS: mean of 4 criteria)
        counted = crit + ([pron_score] if pron_score is not None and pronunciation.get("in_overall") else [])
        mean = sum(counted) / len(counted)
        score = round_half_band(mean) if ielts else round(mean, 1)

        # The written feedback comes from the run closest to the median, preferring runs whose quotes check out
        target = statistics.median(overall_runs)
        for r in results:
            r["_quotes"] = verify_quotes(r.get("feedback", ""), transcript)
        best = min(results, key=lambda r: (len(r["_quotes"][2]) > 0, abs(sum(r["_crit"]) / 3 - target)))
        verified, total, bad = best["_quotes"]

        flags = list(extra_flags or [])
        if score_cap is not None and score > score_cap:
            score = score_cap
            flags.append("capped_short_response")
        if sum(1 for r in results if not r.get("on_topic", True)) * 2 > len(results):
            flags.append("off_topic")
        if bad:
            flags.append("unverified_quote")
        if spread is not None and spread > REVIEW_SPREAD["IELTS" if ielts else "CEFR"]:
            flags.append("scorer_disagreement")
        review_flags = {"scorer_disagreement", "possible_injection", "validation_unverified", "unverified_quote",
                        "off_topic"}
        needs_review = any(f in review_flags for f in flags)

        report = {
            "score": score,
            "level": band_to_level(score) if ielts else score_to_level(score),
            "score_label": (f"Speaking band, IELTS scale ({len(counted)} of 4 criteria)" if ielts
                            else f"Speaking score, CEFR scale ({len(counted)} criteria)"),
            "disclaimer": ("Assessed against the published CEFR and IELTS Speaking descriptors; a teacher can review "
                           "this result. Pronunciation is assessed" + (" and is part of the overall score." if len(counted) == 4
                                                                      else " separately and shown beside the score.")),
            "criteria": {"fluency_coherence": crit[0], "lexical_resource": crit[1], "grammar": crit[2],
                         "pronunciation": pron_score if pron_score is not None else "not assessed"},
            "pronunciation": pronunciation,
            "feedback": best.get("feedback", ""),
            "weakness": best.get("weakness", "General Fluency"),
            "next_step": best.get("next_step", ""),
            "on_topic": "off_topic" not in flags,
            "uncertainty": {"runs": len(results), "spread": spread,
                            "run_scores": [round(x, 2) for x in overall_runs]},
            "quotes": {"verified": verified, "total": total, "unverified": bad},
            "flags": flags,
            "needs_review": needs_review,
            "audit": {"model": MODEL_NAME, "prompt_version": PROMPT_VERSION, "options": options,
                      "scored_at": datetime.utcnow().isoformat() + "Z", **(evidence or {})},
            "scored": True,
        }

        # coaching (corrections, model answer, vocabulary) ran beside the assessor; it is not part of the score
        if hasattr(coaching, "result"):
            try:
                coaching = coaching.result(timeout=120)
            except Exception as e:
                print(f"COACHING UNAVAILABLE: {e}")
                coaching = None
        if coaching:
            from app.services.coaching_agent import delivery_profile
            coaching["delivery"] = delivery_profile(coaching, metrics, on_topic=report["on_topic"])
            report["coaching"] = coaching

        if sync:
            report["synced"] = self._sync_to_learning({
                "user_id": user_id, "score": score, "pathway": pathway, "weakness": report["weakness"],
                "session_id": session_id, "part": part, "criteria": report["criteria"], "metrics": metrics,
                "transcript": transcript, "question": question, "feedback": report["feedback"],
                "next_step": report["next_step"], "flags": flags, "needs_review": needs_review,
                "score_spread": spread, "audit": report["audit"], "coaching": coaching})
        return report

    def _sync_to_learning(self, payload):
        """Fix (D04): retry with back-off, then keep the result in a local outbox for later delivery."""
        self.flush_outbox()
        for wait in (0, 2, 5):
            time.sleep(wait)
            try:
                res = requests.post(f"{LEARNING_SVC}/api/learning/update-progress", json=payload, timeout=60,
                                    headers=internal_headers())
                if res.status_code == 200:
                    return True
            except requests.RequestException as e:
                print(f"FAILED TO SYNC TO LEARNING SVC: {e}")
        with open(OUTBOX, "a", encoding="utf-8") as f:
            f.write(json.dumps({**payload, "queued_at": datetime.utcnow().isoformat()}) + "\n")
        return False

    def flush_outbox(self):
        if not os.path.exists(OUTBOX):
            return
        pending = [json.loads(l) for l in open(OUTBOX, encoding="utf-8") if l.strip()]
        left = []
        for item in pending:
            try:
                item.pop("queued_at", None)
                ok = requests.post(f"{LEARNING_SVC}/api/learning/update-progress", json=item, timeout=60,
                                   headers=internal_headers()).status_code == 200
            except requests.RequestException:
                ok = False
            if not ok:
                left.append(item)
        with open(OUTBOX, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(i) + "\n" for i in left)

    def get_user_summary(self, user_id):
        """
        Retrieves user score metrics from Learning Service (Port 5004)
        and computes status color, CEFR level, or IELTS band based on pathway.
        """
        try:
            url = f"{LEARNING_SVC}/api/learning/user-summary/{user_id}"
            res = requests.get(url, timeout=10, headers=internal_headers())
            if res.status_code == 200:
                data = res.json()
                pathway = data.get("pathway", "CEFR")
                if not data.get("total_sessions"):
                    return {"user_id": user_id, "overall_score": None, "status_color": "GREY", "pathway": pathway,
                            "grade_label": "Not assessed yet", "weakness": "No assessments completed yet"}
                score = float(data.get("overall_score", 0))
                return {
                    "user_id": user_id,
                    "overall_score": score,  # recent level: the last few sessions, not a lifetime mean (S5)
                    "status_color": self._calculate_status_color(score, pathway),
                    "pathway": pathway,
                    "grade_label": self._calculate_grade(score, pathway),
                    "weakness": data.get("weakness", "None"),
                    "criteria": data.get("criteria"),
                    "improvement_index": data.get("improvement_index"),
                    "total_sessions": data.get("total_sessions"),
                    "last_assessed": data.get("last_assessed"),
                    "pending_review": data.get("pending_review", 0),
                }
        except Exception as e:
            print(f"FAILED TO FETCH LEARNING SUMMARY: {e}")

        # Fix (D16): unavailable data is reported as unavailable, not as a failing A1/red result
        return {
            "user_id": user_id,
            "overall_score": None,
            "status_color": "GREY",
            "pathway": None,
            "grade_label": "Unavailable",
            "weakness": "Data temporarily unavailable"
        }

    def _calculate_status_color(self, score, pathway):
        # Status colours follow the CEFR levels of thesis Table 3.4, so both pathways apply one standard:
        # B2 or above GREEN, B1 YELLOW, below B1 RED
        level = band_to_level(score) if is_ielts(pathway) else score_to_level(score)
        return "GREEN" if level in ("B2", "C1", "C2") else "YELLOW" if level == "B1" else "RED"

    def _calculate_grade(self, score, pathway):
        if is_ielts(pathway):
            return f"Band {round_half_band(score):.1f} ({band_to_level(score)})"
        return score_to_level(score)
