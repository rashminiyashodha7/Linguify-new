import google.generativeai as genai
import json
import os
import random
import re
import requests
from app.utils.prompts import TASK_GENERATOR_PROMPT, PART_RULES
from app.services import question_gates
from app.utils.auth_check import internal_headers

# fixed timings per part (preparation, speaking), so the model cannot change them between runs
TIMINGS = {"part_1": (15, 120), "part_2": (60, 120), "part_3": (15, 180)}
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")
MAX_ATTEMPTS = 3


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


class GeminiService:
    def __init__(self):
        genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
        self.model = genai.GenerativeModel('gemini-2.5-flash')
        self._load_rubric()

    def _load_rubric(self):
        """Loads the question quality rubric from text file."""
        rubric_path = os.path.join(os.path.dirname(__file__), '../utils/question_quality_rubik.txt')  # file name as committed
        try:
            with open(rubric_path, 'r', encoding='utf-8') as f:
                self.rubric_content = f.read()
        except OSError as e:
            print(f"Error loading rubric: {e}")
            self.rubric_content = "Standard compliance: Ensure clear, level-appropriate, structurally accurate tasks."

    def target_level(self, user_id, pathway):
        """aim each new task one step above the learner's last assessed level (B1 for a first session)."""
        try:
            res = requests.get(f"{LEARNING_SVC}/api/learning/user-summary/{user_id}", timeout=10,
                               headers=internal_headers())
            data = res.json() if res.status_code == 200 else {}
        except requests.RequestException:
            data = {}
        if not data.get("total_sessions"):
            return "B1"
        score = float(data.get("overall_score", 0))
        level = band_to_level(score) if pathway == "IELTS" else score_to_level(score)
        return LEVELS[min(LEVELS.index(level) + 1, len(LEVELS) - 1)]

    def exemplars(self, part, level, k=3):
        banks = question_gates.BANKS
        if part == "part_1":
            pool = [q["q"] for t in banks["part_1"] for q in t["questions"] if q["level"] == level]
            return random.sample(pool, min(k, len(pool)))
        if part == "part_2":
            return [json.dumps({"cue_card": c["cue"], "bullets": c["bullets"][:3]}) for c in random.sample(banks["part_2"], k)]
        return [q["q"] for q in random.sample(banks["part_3"], k)]

    def generate_novel_task(self, part, pathway, user_id=None, previous_topic=None):
        """
        Generates a novel task based on the Part (1, 2, or 3)
        and the Pathway (IELTS or CEFR).
        Master prompt with target level, bank exemplars and the quality rubric (a model self-check),
        then the independent Stage A gates; a bank item if no generated task passes.
        Returns (task, gate_results, source).
        """
        level = self.target_level(user_id, pathway) if user_id else "B1"
        gate_log = []
        for attempt in range(MAX_ATTEMPTS):
            prompt = (f"{TASK_GENERATOR_PROMPT}\nPathway: {pathway}\nTarget CEFR level: {level}\nPart: {part}\n"
                      f"Rules for this part:\n{PART_RULES[part]}\n")
            if part == "part_3" and previous_topic:
                prompt += f"The Part 2 topic was: \"{previous_topic}\". Every question must develop this theme.\n"
            prompt += "Examples from the research-derived bank (match their style and level, never copy them):\n"
            prompt += "\n".join(f"- {e}" for e in self.exemplars(part, level))
            prompt += (f"\n\nMANDATORY QUALITY RUBRIC:\n{self.rubric_content}\n"
                       "Self-evaluate the task against the rubric before answering, and adjust it if any dimension fails.")
            try:
                response = self.model.generate_content(prompt)
                raw = response.text
                match = re.search(r"\{.*\}", raw, re.DOTALL)
                task = json.loads(match.group(0) if match else raw)
            except Exception as e:
                # Fix (D06): unparseable or failed output is retried, never returned to the learner
                gate_log.append({"attempt": attempt + 1, "error": type(e).__name__})
                continue
            task["target_level"] = level
            passed, gates = question_gates.check(part, pathway, task)
            gate_log.append({"attempt": attempt + 1, **gates})
            if passed:
                return self._finish(part, task), gate_log, "generated"
        return self._finish(part, self.bank_fallback(part, level)), gate_log, "bank_fallback"

    def bank_fallback(self, part, level):
        """A task drawn from the research-derived banks, used when no generated task passes the gates."""
        banks = question_gates.BANKS
        if part == "part_1":
            topic = random.choice(banks["part_1"])
            near = [q for q in topic["questions"] if q["level"] == level] + topic["questions"]
            seen, qs = set(), []
            for q in near:
                if q["q"] not in seen:
                    seen.add(q["q"]); qs.append(q["q"])
            return {"topic": topic["topic"], "questions": qs[:4], "target_level": level}
        if part == "part_2":
            card = random.choice([c for c in banks["part_2"] if 3 <= len(c["bullets"]) <= 4])
            cue = re.sub(r"\s*You should\s*$", "", card["cue"])
            closing = card["closing"] or (card["bullets"][-1] if card["bullets"][-1].lower().startswith("and explain") else "")
            bullets = [b for b in card["bullets"] if b != closing]
            return {"topic": cue, "cue_card": cue, "bullets": bullets[:4], "closing": closing, "target_level": level}
        qs = random.sample(banks["part_3"], 4)
        return {"topic": qs[0]["theme"] or "Discussion", "questions": [q["q"] for q in qs], "target_level": level}

    def _finish(self, part, task):
        prep, speak = TIMINGS[part]
        task["prep_time"], task["speaking_time"] = prep, speak
        if part == "part_2":
            # The speaking room shows a cue card as one prompt with its bullet points (D17)
            task["questions"] = [task.get("cue_card", "")]
        return task
