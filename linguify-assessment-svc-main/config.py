import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    PORT = int(os.getenv('PORT', 5003))
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    WHISPER_MODEL = os.getenv('WHISPER_MODEL', 'base')
    UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', './uploads')
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY')