import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Flask Settings
    DEBUG = os.getenv('DEBUG', 'False') == 'True'
    PORT = int(os.getenv('PORT', 5004))
    
    # Database Settings (MySQL)
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # AI Settings
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    
    # Security
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY')