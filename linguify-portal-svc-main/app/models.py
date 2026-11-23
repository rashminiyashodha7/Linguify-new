from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid
import random
import string

db = SQLAlchemy()

def generate_class_code(length=6):
    """Generates a unique 6-character alphanumeric class code."""
    chars = string.ascii_uppercase + string.digits
    return ''.join(random.choices(chars, k=length))

class Classroom(db.Model):
    __tablename__ = 'classrooms'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    teacher_id = db.Column(db.String(36), nullable=False, index=True)
    class_name = db.Column(db.String(100), nullable=False)
    class_code = db.Column(db.String(10), unique=True, nullable=False, default=generate_class_code)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "teacher_id": self.teacher_id,
            "class_name": self.class_name,
            "class_code": self.class_code,
            "description": self.description,
            "created_at": self.created_at.isoformat()
        }


class JobRoleRequirement(db.Model):
    __tablename__ = 'job_role_requirements'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    recruiter_id = db.Column(db.String(36), nullable=False, index=True)
    role_title = db.Column(db.String(100), nullable=False)  # e.g., "Product Manager"
    min_score = db.Column(db.Float, default=70.0)             # Minimum composite score required
    min_cefr = db.Column(db.String(10), default="B2")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "recruiter_id": self.recruiter_id,
            "role_title": self.role_title,
            "min_score": self.min_score,
            "min_cefr": self.min_cefr
        }

class TeacherInquiry(db.Model):
    __tablename__ = 'teacher_inquiries'
    
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    teacher_id = db.Column(db.String(36), nullable=False, index=True)
    student_email = db.Column(db.String(120), nullable=False)
    class_code = db.Column(db.String(10), nullable=False, index=True)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reply = db.Column(db.Text, nullable=True)  # the teacher's quick feedback (thesis 3.6.7)
    replied_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "teacher_id": self.teacher_id,
            "student_email": self.student_email,
            "class_code": self.class_code,
            "subject": self.subject,
            "message": self.message,
            "created_at": self.created_at.isoformat(),
            "reply": self.reply,
            "replied_at": self.replied_at.isoformat() if self.replied_at else None
        }


def ensure_columns(table, columns):
    """create_all() does not add new columns to an existing table, so they are added here once."""
    inspector = db.inspect(db.engine)
    existing = {c["name"] for c in inspector.get_columns(table)}
    with db.engine.begin() as conn:
        for name, ddl in columns.items():
            if name not in existing:
                conn.execute(db.text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))