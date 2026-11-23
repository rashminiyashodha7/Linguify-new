"""Writes a realistic B1-level spoken answer (with fillers) to the questions given on stdin, for the end-to-end test.
usage: linguify-assessment-svc-main\\.venv\\Scripts\\python.exe tools\\qa\\make_answer.py < questions.txt"""
import os
import sys

from dotenv import load_dotenv

SVC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "linguify-assessment-svc-main")
load_dotenv(os.path.join(SVC, ".env"))
import google.generativeai as genai  # noqa: E402

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
questions = sys.stdin.read()
prompt = ("Write what a Sri Lankan university student at CEFR B1 level might say aloud in about 90 seconds to answer "
          "these speaking-test questions in order. Use simple sentences, a few 'um' fillers and one or two small "
          f"grammar mistakes. Plain text only, no labels.\n\n{questions}")
print(genai.GenerativeModel("gemini-2.5-flash").generate_content(prompt).text.strip())
