from flask import Flask
from flask_cors import CORS
from app.models import db
from config import Config

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    CORS(app)
    db.init_app(app)

    from app.routes.learning_routes import learning_bp
    app.register_blueprint(learning_bp, url_prefix='/api/learning')

    with app.app_context():
        db.create_all()
        from app.models import ensure_columns, NEW_PROGRESS_COLUMNS
        ensure_columns('user_progress', NEW_PROGRESS_COLUMNS)

    return app