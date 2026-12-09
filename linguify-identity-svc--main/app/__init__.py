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
    # every message comes from the system identity "Linguify" (app/services/mailer.py), never a person's name
    app.config['MAIL_DEFAULT_SENDER'] = (os.getenv('MAIL_FROM_NAME', 'Linguify'),
                                         os.getenv('MAIL_FROM_ADDRESS') or os.getenv('MAIL_USERNAME'))
    app.mail = Mail(app)
    app.otp_store = {}

    # Register Blueprints
    from app.routes.auth_routes import auth_bp
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    from app.routes.account_routes import account_bp  # profile, photo, security, e-mail preferences
    app.register_blueprint(account_bp, url_prefix='/api/auth')
    from app.routes.engagement_routes import engagement_bp  # notifications, feedback, interface preferences
    app.register_blueprint(engagement_bp, url_prefix='/api/auth')

    # Create tables automatically for development
    with app.app_context():
        db.create_all()
        from app.models import ensure_columns, ensure_role_enum
        ensure_columns('users', {'recruiter_visible': 'BOOLEAN NOT NULL DEFAULT 0',
                                 'visibility_updated_at': 'DATETIME NULL',
                                 'status': "VARCHAR(20) NOT NULL DEFAULT 'active'",
                                 'full_name': 'VARCHAR(120) NULL', 'country': 'VARCHAR(60) NULL',
                                 'ui_language': 'VARCHAR(5) NULL', 'last_login_at': 'DATETIME NULL',
                                 'job_field': 'VARCHAR(80) NULL', 'career_role': 'VARCHAR(60) NULL', 'career_tier': 'VARCHAR(20) NULL', 'teaching_pathways': 'VARCHAR(10) NULL', 'linkedin_url': 'VARCHAR(200) NULL', 'goal': 'VARCHAR(40) NULL',
                                 'target_level': 'VARCHAR(2) NULL', 'target_date': 'DATE NULL',
                                 'goal_set_at': 'DATETIME NULL', 'guardian_consent_at': 'DATETIME NULL',
                                 'share_token': 'VARCHAR(40) NULL', 'share_settings': 'JSON NULL',
                                 'org_name': 'VARCHAR(120) NULL', 'org_website': 'VARCHAR(200) NULL',
                                 'org_registration': 'VARCHAR(60) NULL', 'org_submitted_at': 'DATETIME NULL',
                                 'org_verified_at': 'DATETIME NULL', 'org_verified_by': 'VARCHAR(36) NULL',
                                 'username': 'VARCHAR(30) NULL', 'headline': 'VARCHAR(120) NULL',
                                 'bio': 'VARCHAR(500) NULL', 'institution': 'VARCHAR(120) NULL',
                                 'avatar': 'MEDIUMBLOB NULL', 'avatar_version': 'VARCHAR(16) NULL',
                                 'token_version': 'INTEGER NOT NULL DEFAULT 0', 'notify_prefs': 'JSON NULL',
                                 'password_changed_at': 'DATETIME NULL', 'ui_prefs': 'JSON NULL',
                                 'staff_details': 'JSON NULL'})
        ensure_role_enum()
        try:  # usernames are unique (several accounts may have none)
            with db.engine.begin() as conn:
                names = [i["name"] for i in db.inspect(db.engine).get_indexes('users')]
                if not any("username" in n for n in names):
                    conn.execute(db.text("CREATE UNIQUE INDEX ix_users_username ON users (username)"))
        except Exception as e:  # noqa: BLE001
            print("[identity] username index:", e)

    # tokens are checked against the user's token version straight from the database here
    from app.utils.auth_check import set_version_lookup

    def _version(user_id):
        with app.app_context():
            from app.models import User
            u = User.query.get(user_id) if user_id else None
            return (u.token_version or 0) if u and u.status == 'active' else -1
    set_version_lookup(_version)

    return app
