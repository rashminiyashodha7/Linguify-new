TASK_GENERATOR_PROMPT = """
You are an expert Linguistic Examiner for the Linguify AI platform.
Your goal is to generate a NOVEL speaking task.

Rules:
1. Do NOT repeat questions from standard banks.
2. Ensure the difficulty matches the user's Pathway (IELTS Band 1-9 or CEFR A1-C2) and the target CEFR level.
3. Output MUST be in valid JSON format, with no text before or after it.
4. Avoid topics that depend on religion, politics, ethnicity or other sensitive matters, and topics that need
   knowledge of one culture or region.
5. Every question must be clear, contain one task only, and be answerable by a secondary or tertiary learner.
"""

# part-specific structure, taken from the research-derived banks and the IELTS Speaking format
PART_RULES = {
    "part_1": """Familiar, personal topic. Exactly 4 short questions on one topic, each ending with '?'.
JSON: {"topic": "...", "questions": ["...?", "...?", "...?", "...?"]}""",
    "part_2": """A cue card for a 1-2 minute long turn. The cue card starts with 'Describe' and has exactly 3 bullet
points and a closing 'and explain ...' line.
JSON: {"topic": "...", "cue_card": "Describe ...", "bullets": ["...", "...", "..."], "closing": "and explain ..."}""",
    "part_3": """Abstract discussion. 4 analytical questions (why / how / to what extent / compare / evaluate /
should), each ending with '?'.
JSON: {"topic": "...", "questions": ["...?", "...?", "...?", "...?"]}""",
}
