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
        from app.models import ensure_columns, ensure_precise_times
        ensure_columns('teacher_inquiries', {'reply': 'TEXT NULL', 'replied_at': 'DATETIME NULL',
                                             'student_id': 'VARCHAR(36) NULL', 'last_message_at': 'DATETIME NULL',
                                             'teacher_read_at': 'DATETIME NULL', 'student_read_at': 'DATETIME NULL',
                                             'hidden_by_teacher': 'DATETIME NULL', 'hidden_by_student': 'DATETIME NULL'})
        ensure_columns('job_role_requirements', {
            'competencies': 'JSON NULL', 'scale_levels': 'JSON NULL', 'descriptors': 'JSON NULL',
            'recommended_level': 'VARCHAR(2) NULL', 'onet_occupation': 'VARCHAR(160) NULL', 'justification': 'TEXT NULL',
            'published': 'BOOLEAN NOT NULL DEFAULT 0', 'job_url': 'VARCHAR(300) NULL', 'location': 'VARCHAR(120) NULL',
            'closes_at': 'DATETIME NULL', 'org_name': 'VARCHAR(120) NULL', 'updated_at': 'DATETIME NULL'})
        ensure_columns('job_role_requirements', {'catalogue_role': 'VARCHAR(60) NULL', 'catalogue_tier': 'VARCHAR(20) NULL'})
        new_flag = 'completion_notified' not in {c["name"] for c in db.inspect(db.engine).get_columns('screening_invites')}
        ensure_columns('screening_invites', {'decision': 'VARCHAR(12) NULL', 'decision_note': 'TEXT NULL',
                                             'decided_at': 'DATETIME NULL',
                                             'completion_notified': 'BOOLEAN NOT NULL DEFAULT 0'})
        if new_flag:  # tasks completed before this version are not announced again
            with db.engine.begin() as conn:
                conn.execute(db.text("UPDATE screening_invites SET completion_notified = 1 WHERE status = 'completed'"))
        ensure_columns('contact_messages', {'reply': 'TEXT NULL', 'replied_at': 'DATETIME NULL',
                                            'replied_by': 'VARCHAR(160) NULL'})
        ensure_precise_times()
        from app.services.crypto import encrypt_existing  # private messages encrypted at rest
        encrypt_existing(db)

    app.register_blueprint(teacher_bp)
    app.register_blueprint(recruiter_bp)
    app.register_blueprint(student_portal_bp)
    app.register_blueprint(billing_bp)
    app.register_blueprint(internal_billing_bp)
    from app.routes.admin_routes import admin_bp
    app.register_blueprint(admin_bp)
    from app.routes.jobs_routes import jobs_bp
    app.register_blueprint(jobs_bp)
    from app.routes.screening_routes import screening_bp, internal_screening_bp, public_bp
    app.register_blueprint(screening_bp)
    app.register_blueprint(internal_screening_bp)
    app.register_blueprint(public_bp)
    from app.routes.history_routes import history_bp  # score history and session reports (consent-checked)
    app.register_blueprint(history_bp)
    from app.routes.hub_routes import hub_bp  # requirement builder, applicants, invitations, verification
    app.register_blueprint(hub_bp)
    from app.routes.account_routes import account_bp  # the user's own data export and account deletion
    app.register_blueprint(account_bp)
    from app.routes.classroom_routes import classroom_bp  # learners' classes, messages, review requests
    app.register_blueprint(classroom_bp)
    from app.routes.cv_routes import cv_bp  # the learner's CV, opened by recruiters who may see the profile
    app.register_blueprint(cv_bp)
    from app.routes.site_routes import site_bp  # public settings for the web client, contact form
    app.register_blueprint(site_bp)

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