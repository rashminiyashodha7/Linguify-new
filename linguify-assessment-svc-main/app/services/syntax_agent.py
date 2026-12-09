import json

from app.services.llm import generate_json, fenced, DATA_NOTICE


class SyntaxAgent:
    def analyze(self, transcript):
        """Grammar and vocabulary analysis, returned as JSON text for the assessor."""
        prompt = f"""
        {DATA_NOTICE}
        Analyze the following transcript of spoken English for:
        1. Grammatical Range and Accuracy.
        2. Lexical Diversity (Vocabulary).
        3. Specific errors found.

        {fenced("TRANSCRIPT", transcript)}
        Return JSON with the keys "grammar" (one sentence), "vocabulary" (one sentence) and "errors"
        (a list of objects {{"quote": exact words from the transcript, "correction": "..."}}).
        """
        # low temperature for repeatable analysis (Experiment E2 showed run-to-run variation)
        try:
            return json.dumps(generate_json(prompt, role="syntax"))
        except Exception as e:
            print(f"Syntax Agent Error: {e}")
            return json.dumps({"grammar": "not available", "vocabulary": "not available", "errors": []})
