import google.generativeai as genai
import json
import os

from app.services.usage import log_usage

FALLBACK = ["Review basic grammar", "Practice Part 1 questions", "Record a 2-minute speech"]


MEASURE_TEXT = {"speech_rate_wpm": "speaking speed", "articulation_rate_wpm": "speed between pauses",
                "pauses_per_minute": "pauses", "mean_pause_s": "length of pauses", "fillers_per_minute": "fillers (um, uh)",
                "mtld": "variety of words", "word_count": "amount said", "length_fit": "use of the speaking time"}


def level_context(state):
    """The level-model facts the plan must follow (empty before the first assessment)."""
    if not state or state.get("status") != "active":
        return ""
    lines = [f"Working level (the level the next questions are aimed at): CEFR {state['working_level']}.",
             f"Trend since earlier sessions: {state['trend']}" + (f" (change {state['change']})" if state.get("change") is not None else "") + "."]
    if state.get("drop", {}).get("detected") or state.get("drop", {}).get("below_peak"):
        lines.append(f"The learner was at CEFR {state['peak_level']} before and has dropped; the plan rebuilds "
                     "the skills that declined, step by step, at the working level.")
    declined = state.get("comparison", {}).get("declined", [])
    if declined:
        lines.append("Declined since earlier sessions: " + "; ".join(
            f"{MEASURE_TEXT.get(d['name'], d['name'].replace('_', ' '))} {d['before']} -> {d['latest']}"
            for d in declined) + ".")
    f = state.get("focus", {})
    if f.get("criteria"):
        areas = [c.replace("_", " ") for c in f["criteria"]] + [MEASURE_TEXT.get(m, m) for m in f.get("measures", [])]
        lines.append("Focus areas: " + ", ".join(areas) + ".")
    return " ".join(lines)


class RoadmapService:
    def generate_weekly_plan(self, score, pathway, weakness, criteria=None, recent_weaknesses=None, level=None,
                             state=None, goal_text=""):
        """5-day plan built from the recent record (criterion averages and recurring weaknesses) and the level
        model (working level, trend, what declined since earlier sessions), not from a single answer, so it
        stays stable, is pitched at the level the questions are aimed at and targets what got worse first."""
        model = genai.GenerativeModel(os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
        prompt = f"""
        A learner on the {pathway} pathway has a current speaking score of {score} (about CEFR {level or 'unknown'}).
        Average criterion scores over the last assessments: {json.dumps(criteria or {})}.
        Weaknesses noted recently: {json.dumps((recent_weaknesses or [weakness])[:5])}.
        Primary weakness: {weakness}.
        {level_context(state)}
        {goal_text or ""}
        Generate a 5-day personalized speaking practice plan. Pitch every task at the working level and, on the
        last day, include one task slightly above it. Target the focus areas first. Train delivery: speaking with
        confidence (fewer long pauses and fillers), staying relevant to the question, accurate grammar and words,
        the intended meaning, and the right register for the situation.
        Each task is one sentence, concrete, takes 15-20 minutes, and suits the learner's level.
        Return a JSON array of 5 strings.
        """
        try:
            try:
                response = model.generate_content(
                    prompt, generation_config={"temperature": 0.3, "response_mime_type": "application/json"})
            except (ValueError, TypeError):  # older google-generativeai releases have no JSON mode
                response = model.generate_content(prompt, generation_config={"temperature": 0.3})
            log_usage(response, "roadmap", prompt_text=prompt)
            cleaned = response.text.strip().replace('```json', '').replace('```', '')
            tasks = json.loads(cleaned)
            if isinstance(tasks, list) and tasks:
                return [str(t) for t in tasks][:5]
        except Exception as e:
            print(f"Roadmap generation failed: {e}")
        return FALLBACK
