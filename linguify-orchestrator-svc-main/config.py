import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Flask Settings
    DEBUG = os.getenv('DEBUG', 'False') == 'True'
    PORT = int(os.getenv('PORT', 5002))
    
    # Database Settings
    MONGO_URI = os.getenv('MONGO_URI')
    
    # AI Settings
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    
    # Security (Must match Identity Service to decode tokens)
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY')