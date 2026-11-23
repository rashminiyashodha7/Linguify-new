import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SQLALCHEMY_DATABASE_URI = os.getenv(
        'DATABASE_URL', 
        'mysql+pymysql://root:password@localhost/linguify_db'
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    LEARNING_SERVICE_URL = os.getenv('LEARNING_SERVICE_URL', 'http://localhost:5004')
    
    # SMTP Email Configuration
    SMTP_SERVER = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
    SMTP_PORT = int(os.getenv('SMTP_PORT', 587))
    SENDER_EMAIL = os.getenv('SENDER_EMAIL', 'noreply@linguify.ai')
    SENDER_PASSWORD = os.getenv('SENDER_PASSWORD', '')