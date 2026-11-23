from flask import Flask
from flask_cors import CORS
from pymongo import MongoClient
from config import Config

# Global Mongo Client
mongo_client = None
db = None

def create_app():
    global mongo_client, db
    
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # Initialize Plugins
    CORS(app)
    
    # Initialize MongoDB
    mongo_client = MongoClient(app.config['MONGO_URI'])
    db = mongo_client.get_database() # Connects to 'linguify_orchestrator'
    
    # Register Blueprints
    from app.routes.session_routes import session_bp, internal_session_bp
    app.register_blueprint(session_bp, url_prefix='/api/session')
    app.register_blueprint(internal_session_bp)
    
    return app