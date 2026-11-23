from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid

db = SQLAlchemy()

LEARNER_ROLES = ('School Student', 'University Student', 'Working Professional')
STAFF_ROLES = ('Teacher', 'Recruiter')
ROLES_ALL = LEARNER_ROLES + STAFF_ROLES + ('Admin',)

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    
    # Pre-defined roles from your requirements; Admin accounts are created only with tools/admin/create_admin.py
    role = db.Column(db.Enum(*ROLES_ALL), nullable=False)

    # The assigned pathway
    pathway = db.Column(db.Enum('IELTS', 'CEFR'), nullable=False)

    is_verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Account administration: staff accounts wait for an administrator's approval; suspended accounts cannot sign in
    status = db.Column(db.String(20), default='active', nullable=False)  # active | pending | suspended
    full_name = db.Column(db.String(120), nullable=True)
    country = db.Column(db.String(60), nullable=True)
    ui_language = db.Column(db.String(5), nullable=True)  # en | si | ta
    last_login_at = db.Column(db.DateTime, nullable=True)

    # Privacy (PDPA No. 9 of 2022): learners are hidden from recruiters until they opt in.
    # School students are treated as minors and can never be listed.
    recruiter_visible = db.Column(db.Boolean, default=False, nullable=False)
    visibility_updated_at = db.Column(db.DateTime, nullable=True)

    # Class enrollments for students
    enrollments = db.relationship('ClassEnrollment', backref='user', lazy=True)

    @property
    def can_share_with_recruiters(self):
        return self.role in ('University Student', 'Working Professional')

    def to_dict(self):
        return {
            "id": self.id,
            "email": self.email,
            "role": self.role,
            "pathway": self.pathway,
            "recruiter_visible": bool(self.recruiter_visible),
            "full_name": self.full_name,
            "country": self.country,
            "ui_language": self.ui_language,
            "status": self.status
        }

    def admin_dict(self):
        return {**self.to_dict(), "created_at": self.created_at.isoformat() if self.created_at else None,
                "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
                "is_verified": bool(self.is_verified)}


def ensure_columns(table, columns):
    """create_all() does not add new columns to an existing table, so they are added here once."""
    inspector = db.inspect(db.engine)
    existing = {c["name"] for c in inspector.get_columns(table)}
    with db.engine.begin() as conn:
        for name, ddl in columns.items():
            if name not in existing:
                conn.execute(db.text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))


def ensure_role_enum():
    """Adds the Admin role to an existing users.role ENUM column (MySQL)."""
    if db.engine.dialect.name != "mysql":
        return
    with db.engine.begin() as conn:
        col_type = conn.execute(db.text(
            "SELECT COLUMN_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'role'")).scalar() or ""
        if "'Admin'" not in col_type:
            values = ", ".join(f"'{r}'" for r in ROLES_ALL)
            conn.execute(db.text(f"ALTER TABLE users MODIFY role ENUM({values}) NOT NULL"))


class ClassEnrollment(db.Model):
    __tablename__ = 'class_enrollments'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)
    class_code = db.Column(db.String(10), nullable=False, index=True)
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "class_code": self.class_code,
            "joined_at": self.joined_at.isoformat()
        }

# from flask_sqlalchemy import SQLAlchemy
# from datetime import datetime
# import uuid

# db = SQLAlchemy()

# class User(db.Model):
#     __tablename__ = 'users'
    
#     id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
#     email = db.Column(db.String(120), unique=True, nullable=False)
#     password_hash = db.Column(db.String(255), nullable=False)
    
#     # Pre-defined roles from your requirements
#     role = db.Column(db.Enum('School Student', 'University Student', 'Working Professional', 'Teacher', 'Recruiter'), nullable=False)
    
#     # The assigned pathway
#     pathway = db.Column(db.Enum('IELTS', 'CEFR'), nullable=False)
    
#     is_verified = db.Column(db.Boolean, default=False)
#     created_at = db.Column(db.DateTime, default=datetime.utcnow)

#     def to_dict(self):
#         return {
#             "id": self.id,
#             "email": self.email,
#             "role": self.role,
#             "pathway": self.pathway
#         }