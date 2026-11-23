import os
from flask import Flask
from flask_cors import CORS
from flask_mail import Mail
from app.models import db
from config import Config

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize Plugins
    CORS(app)
    db.init_app(app)

    # SMTP mail and the in-memory code store, as in run.py, so either way of starting the app supports sign-up
    app.config['MAIL_SERVER'] = 'smtp.gmail.com'
    app.config['MAIL_PORT'] = 587
    app.config['MAIL_USE_TLS'] = True
    app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
    app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
    app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_USERNAME')
    app.mail = Mail(app)
    app.otp_store = {}

    # Register Blueprints
    from app.routes.auth_routes import auth_bp
    app.register_blueprint(auth_bp, url_prefix='/api/auth')

    # Create tables automatically for development
    with app.app_context():
        db.create_all()
        from app.models import ensure_columns, ensure_role_enum
        ensure_columns('users', {'recruiter_visible': 'BOOLEAN NOT NULL DEFAULT 0',
                                 'visibility_updated_at': 'DATETIME NULL',
                                 'status': "VARCHAR(20) NOT NULL DEFAULT 'active'",
                                 'full_name': 'VARCHAR(120) NULL', 'country': 'VARCHAR(60) NULL',
                                 'ui_language': 'VARCHAR(5) NULL', 'last_login_at': 'DATETIME NULL'})
        ensure_role_enum()

    return app
