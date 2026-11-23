import google.generativeai as genai
import json
import os

FALLBACK = ["Review basic grammar", "Practice Part 1 questions", "Record a 2-minute speech"]


class RoadmapService:
    def generate_weekly_plan(self, score, pathway, weakness, criteria=None, recent_weaknesses=None, level=None):
        """5-day plan built from the recent record (criterion averages and recurring weaknesses),
        not from a single answer, so it stays stable and targets the weakest criterion."""
        model = genai.GenerativeModel(os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
        prompt = f"""
        A learner on the {pathway} pathway has a current speaking score of {score} (about CEFR {level or 'unknown'}).
        Average criterion scores over the last assessments: {json.dumps(criteria or {})}.
        Weaknesses noted recently: {json.dumps((recent_weaknesses or [weakness])[:5])}.
        Primary weakness: {weakness}.
        Generate a 5-day personalized speaking practice plan that targets the weakest criterion first.
        Each task is one sentence, concrete, takes 15-20 minutes, and suits the learner's level.
        Return a JSON array of 5 strings.
        """
        try:
            try:
                response = model.generate_content(
                    prompt, generation_config={"temperature": 0.3, "response_mime_type": "application/json"})
            except (ValueError, TypeError):  # older google-generativeai releases have no JSON mode
                response = model.generate_content(prompt, generation_config={"temperature": 0.3})
            cleaned = response.text.strip().replace('```json', '').replace('```', '')
            tasks = json.loads(cleaned)
            if isinstance(tasks, list) and tasks:
                return [str(t) for t in tasks][:5]
        except Exception as e:
            print(f"Roadmap generation failed: {e}")
        return FALLBACK
