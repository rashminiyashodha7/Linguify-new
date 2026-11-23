from flask import Flask
from flask_cors import CORS
from app.models import db
from app.routes.teacher_routes import teacher_bp
from app.routes.recruiter_routes import recruiter_bp
from app.routes.student_portal_routes import student_portal_bp
from app.billing import models as billing_models  # noqa: F401  (registers the billing tables)
from app.billing.routes import billing_bp, internal_billing_bp
import os

def create_app():
    app = Flask(__name__)
    CORS(app)

    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///portal.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)

    with app.app_context():
        db.create_all()
        from app.models import ensure_columns
        ensure_columns('teacher_inquiries', {'reply': 'TEXT NULL', 'replied_at': 'DATETIME NULL'})

    app.register_blueprint(teacher_bp)
    app.register_blueprint(recruiter_bp)
    app.register_blueprint(student_portal_bp)
    app.register_blueprint(billing_bp)
    app.register_blueprint(internal_billing_bp)
    from app.routes.admin_routes import admin_bp
    app.register_blueprint(admin_bp)

    @app.route('/health', methods=['GET'])
    def health():
        return {"status": "healthy", "service": "linguify-portal-svc"}, 200

    # Fix (D11): lets the identity service check a class code before enrolling (service-to-service only)
    from app.utils.auth_check import internal_only

    @app.route('/internal/class-exists/<class_code>', methods=['GET'])
    @internal_only
    def class_exists(class_code):
        from app.models import Classroom
        found = Classroom.query.filter_by(class_code=class_code.strip().upper()).first()
        return {"exists": found is not None}, 200

    return app