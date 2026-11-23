from app import create_app
import google.generativeai as genai
import os

app = create_app()

# Configure AI globally for the Learning Service
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

if __name__ == "__main__":
    app.run(port=5004, debug=True)