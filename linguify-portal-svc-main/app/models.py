from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid
import random
import string
from app.services.crypto import EncryptedText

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
    # CEFR workplace scales the role needs at min_cefr (data/workplace_bank.json "competencies")
    competencies = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Requirement set by descriptor-based standard setting (requirement builder): the recruiter picks can-do
    # statements of the job (data/role_descriptors.json); each scale needs the highest level among its chosen
    # statements, or a level set by hand. recommended_level: the O*NET level of the role (the reference point);
    # justification: why the role needs more than one level above it (job-relatedness record).
    scale_levels = db.Column(db.JSON, nullable=True)
    descriptors = db.Column(db.JSON, nullable=True)
    recommended_level = db.Column(db.String(2), nullable=True)
    onet_occupation = db.Column(db.String(160), nullable=True)
    justification = db.Column(db.Text, nullable=True)
    # A published requirement is a card that opted-in learners who meet it can see and answer with interest
    published = db.Column(db.Boolean, default=False, nullable=False)
    job_url = db.Column(db.String(300), nullable=True)
    location = db.Column(db.String(120), nullable=True)
    closes_at = db.Column(db.DateTime, nullable=True)
    org_name = db.Column(db.String(120), nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)
    # the role and seniority tier from Linguify's job catalogue (data/jobs), the same list learners see
    catalogue_role = db.Column(db.String(60), nullable=True)
    catalogue_tier = db.Column(db.String(20), nullable=True)

    @property
    def levels(self):
        """{scale: CEFR level}; older requirements: every named scale at min_cefr."""
        if self.scale_levels:
            return dict(self.scale_levels)
        return {c: self.min_cefr for c in (self.competencies or [])}

    @property
    def is_open(self):
        return bool(self.published) and (self.closes_at is None or self.closes_at > datetime.utcnow())

    def to_dict(self):
        iso = lambda d: d.isoformat() if d else None  # noqa: E731
        return {
            "id": self.id,
            "recruiter_id": self.recruiter_id,
            "role_title": self.role_title,
            "min_score": self.min_score,
            "min_cefr": self.min_cefr,
            "competencies": self.competencies or [],
            "scale_levels": self.levels, "descriptors": self.descriptors or [],
            "recommended_level": self.recommended_level, "onet_occupation": self.onet_occupation,
            "justification": self.justification, "published": bool(self.published), "open": self.is_open,
            "job_url": self.job_url, "location": self.location, "closes_at": iso(self.closes_at),
            "org_name": self.org_name, "created_at": iso(self.created_at), "updated_at": iso(self.updated_at),
            "catalogue_role": self.catalogue_role, "catalogue_tier": self.catalogue_tier,
            "catalogue_category": self.catalogue_category,
        }

    @property
    def catalogue_category(self):
        if not self.catalogue_role:
            return None
        from app.services import job_fit
        role = next((r for r in job_fit.catalogue()["roles"] if r["id"] == self.catalogue_role), None)
        return role["category"] if role else None


class Application(db.Model):
    """A candidate a recruiter verifies for one requirement. source 'link': the candidate gave the recruiter a
    share link (their own act, e.g. in an application on LinkedIn); 'interest': the candidate answered a published
    requirement card. Access lasts as long as that consent does: a revoked or expired link, or a withdrawn
    interest, ends it."""
    __tablename__ = 'applications'
    __table_args__ = (db.UniqueConstraint('requirement_id', 'candidate_id', name='uq_application'),)
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    recruiter_id = db.Column(db.String(36), nullable=False, index=True)
    requirement_id = db.Column(db.String(36), nullable=False, index=True)
    candidate_id = db.Column(db.String(36), nullable=False, index=True)
    source = db.Column(db.String(12), nullable=False, default='link')
    grant_token = db.Column(db.String(40), nullable=True)
    status = db.Column(db.String(14), nullable=False, default='new')  # new | shortlisted | not_selected
    note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)


class Invitation(db.Model):
    """A structured request from a verified recruiter instead of free messages: 'reports' (open my full session
    reports) or 'contact' (give my e-mail address). Nothing is shared until the learner accepts."""
    __tablename__ = 'invitations'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    recruiter_id = db.Column(db.String(36), nullable=False, index=True)
    candidate_id = db.Column(db.String(36), nullable=False, index=True)
    kind = db.Column(db.String(10), nullable=False)  # reports | contact
    requirement_id = db.Column(db.String(36), nullable=True)
    role_title = db.Column(db.String(120), nullable=True)
    message = db.Column(db.String(300), nullable=True)
    status = db.Column(db.String(10), nullable=False, default='pending')  # pending|accepted|declined|withdrawn|expired
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    responded_at = db.Column(db.DateTime, nullable=True)
    expires_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        iso = lambda d: d.isoformat() if d else None  # noqa: E731
        return {"id": self.id, "kind": self.kind, "role_title": self.role_title, "message": self.message,
                "status": self.status, "requirement_id": self.requirement_id, "created_at": iso(self.created_at),
                "responded_at": iso(self.responded_at), "expires_at": iso(self.expires_at)}


class InterestSignal(db.Model):
    """A learner's answer to a published requirement card: "I am interested; you may assess my evidence".
    Each learner has a few per month, so a signal means something (preference signalling in congested matching
    markets, Coles, Kushnir & Niederle 2013)."""
    __tablename__ = 'interest_signals'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    requirement_id = db.Column(db.String(36), nullable=False, index=True)
    candidate_id = db.Column(db.String(36), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    withdrawn_at = db.Column(db.DateTime, nullable=True)


class RecruiterReport(db.Model):
    """A learner reports a recruiter (suspected scam, harassment, misleading offer). Open reports from several
    learners stop the recruiter's invitations until an administrator reviews them."""
    __tablename__ = 'recruiter_reports'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    recruiter_id = db.Column(db.String(36), nullable=False, index=True)
    reporter_id = db.Column(db.String(36), nullable=False, index=True)
    reason = db.Column(db.String(20), nullable=False)  # scam | harassment | misleading | other
    detail = db.Column(db.String(1000), nullable=True)
    ref = db.Column(db.String(36), nullable=True)  # the invitation or screening task it is about
    status = db.Column(db.String(10), nullable=False, default='open')  # open | dismissed | upheld
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime, nullable=True)
    resolved_by = db.Column(db.String(36), nullable=True)

    def to_dict(self):
        iso = lambda d: d.isoformat() if d else None  # noqa: E731
        return {"id": self.id, "recruiter_id": self.recruiter_id, "reporter_id": self.reporter_id,
                "reason": self.reason, "detail": self.detail, "ref": self.ref, "status": self.status,
                "created_at": iso(self.created_at), "resolved_at": iso(self.resolved_at)}


class ScreeningInvite(db.Model):
    """A recruiter's role-specific screening task: a workplace speaking assessment for one job that the invited
    learner takes in Linguify (first-round interview practice for the learner, a screen for the recruiter).
    The recruiter pays for it; the learner sees the results with their own coaching, and agrees to share them
    with this recruiter by starting the task."""
    __tablename__ = 'screening_invites'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    recruiter_id = db.Column(db.String(36), nullable=False, index=True)
    candidate_id = db.Column(db.String(36), nullable=False, index=True)
    role_title = db.Column(db.String(120), nullable=False)
    job_description = db.Column(db.Text, nullable=True)
    competencies = db.Column(db.JSON, nullable=True)
    required_level = db.Column(db.String(2), nullable=True)
    message = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(12), nullable=False, default='invited')  # invited|started|completed|declined|cancelled
    session_id = db.Column(db.String(36), nullable=True)
    result = db.Column(db.JSON, nullable=True)  # snapshot of the session result when completed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=True)
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    # the recruiter's decision after reviewing a completed task: matched | not_matched (the learner is told)
    decision = db.Column(db.String(12), nullable=True)
    decision_note = db.Column(EncryptedText, nullable=True)
    decided_at = db.Column(db.DateTime, nullable=True)
    completion_notified = db.Column(db.Boolean, nullable=False, default=False)

    def to_dict(self):
        iso = lambda d: d.isoformat() if d else None  # noqa: E731
        return {"id": self.id, "role_title": self.role_title, "job_description": self.job_description,
                "competencies": self.competencies or [], "required_level": self.required_level,
                "message": self.message, "status": self.status, "session_id": self.session_id,
                "created_at": iso(self.created_at), "expires_at": iso(self.expires_at),
                "started_at": iso(self.started_at), "completed_at": iso(self.completed_at),
                "decision": self.decision, "decision_note": self.decision_note, "decided_at": iso(self.decided_at)}

class TeacherInquiry(db.Model):
    """A conversation between a learner and the teacher of a class they joined (Messages). The first message's
    subject and text are kept here for older screens and the admin console; every message, including the first,
    is a ClassMessage. Each side can hide the conversation from their own list without deleting it for the other
    (hidden_by_teacher / hidden_by_student); read markers give the unread counts."""
    __tablename__ = 'teacher_inquiries'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    teacher_id = db.Column(db.String(36), nullable=False, index=True)
    student_email = db.Column(db.String(120), nullable=False)
    student_id = db.Column(db.String(36), nullable=True, index=True)
    class_code = db.Column(db.String(10), nullable=False, index=True)
    subject = db.Column(EncryptedText, nullable=False)  # encrypted at rest (services/crypto.py)
    message = db.Column(EncryptedText, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reply = db.Column(EncryptedText, nullable=True)  # the teacher's latest reply (thesis 3.6.7), for older screens
    replied_at = db.Column(db.DateTime, nullable=True)
    last_message_at = db.Column(db.DateTime, nullable=True, index=True)
    teacher_read_at = db.Column(db.DateTime, nullable=True)
    student_read_at = db.Column(db.DateTime, nullable=True)
    hidden_by_teacher = db.Column(db.DateTime, nullable=True)
    hidden_by_student = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        iso = lambda d: d.isoformat() if d else None  # noqa: E731
        return {
            "id": self.id,
            "teacher_id": self.teacher_id,
            "student_email": self.student_email,
            "student_id": self.student_id,
            "class_code": self.class_code,
            "subject": self.subject,
            "message": self.message,
            "created_at": iso(self.created_at),
            "reply": self.reply,
            "replied_at": iso(self.replied_at),
            "last_message_at": iso(self.last_message_at or self.created_at),
        }


class ClassMessage(db.Model):
    """One message in a conversation. kind: text, review_request (the learner shared an assessment) or review
    (the teacher finished a review); ref holds the review request id. A deleted message stays as a placeholder
    ("This message was deleted"), so the other person's view does not change silently."""
    __tablename__ = 'class_messages'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    thread_id = db.Column(db.String(36), nullable=False, index=True)
    sender_id = db.Column(db.String(36), nullable=False)
    sender_role = db.Column(db.String(10), nullable=False)  # learner | teacher
    body = db.Column(EncryptedText, nullable=False)  # encrypted at rest
    kind = db.Column(db.String(16), nullable=False, default='text')
    ref = db.Column(db.String(36), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    edited_at = db.Column(db.DateTime, nullable=True)
    deleted_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self, me=None):
        iso = lambda d: d.isoformat() if d else None  # noqa: E731
        return {"id": self.id, "thread_id": self.thread_id, "sender_role": self.sender_role,
                "mine": me is not None and self.sender_id == me, "kind": self.kind, "ref": self.ref,
                "body": None if self.deleted_at else self.body, "deleted": self.deleted_at is not None,
                "created_at": iso(self.created_at), "edited_at": iso(self.edited_at)}


class ReviewRequest(db.Model):
    """A learner shares one assessment (its full report) with the teacher of a class they joined and asks for a
    review. Only the shared session is visible to the teacher through this request; the learner can withdraw it
    until it is reviewed. The teacher's review (scores confirmed or corrected per answer, comments, practice
    advice) is stored with each answer in the learning service and summarised here."""
    __tablename__ = 'review_requests'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    learner_id = db.Column(db.String(36), nullable=False, index=True)
    teacher_id = db.Column(db.String(36), nullable=False, index=True)
    class_code = db.Column(db.String(10), nullable=False, index=True)
    session_id = db.Column(db.String(36), nullable=False, index=True)
    note = db.Column(EncryptedText, nullable=True)  # encrypted at rest; the learner's question for the teacher
    status = db.Column(db.String(12), nullable=False, default='waiting')  # waiting | reviewed | withdrawn
    summary = db.Column(db.JSON, nullable=True)                # date, level, score, track of the shared session
    feedback = db.Column(db.JSON, nullable=True)               # overall comment, strengths, to improve, practice
    thread_id = db.Column(db.String(36), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        iso = lambda d: d.isoformat() if d else None  # noqa: E731
        return {"id": self.id, "learner_id": self.learner_id, "teacher_id": self.teacher_id,
                "class_code": self.class_code, "session_id": self.session_id, "note": self.note,
                "status": self.status, "summary": self.summary or {}, "feedback": self.feedback,
                "thread_id": self.thread_id, "created_at": iso(self.created_at), "reviewed_at": iso(self.reviewed_at)}


# Conversation times need sub-second precision: MySQL DATETIME keeps whole seconds, so two messages sent in the
# same second would tie in the order, and a reply in the same second as "read" would not count as unread.
PRECISE_TIMES = {"class_messages": ("created_at", "deleted_at", "edited_at"),
                 "teacher_inquiries": ("last_message_at", "teacher_read_at", "student_read_at")}


def ensure_precise_times():
    if db.engine.dialect.name != "mysql":
        return
    with db.engine.begin() as conn:
        for table, cols in PRECISE_TIMES.items():
            for col in cols:
                p = conn.execute(db.text(
                    "SELECT DATETIME_PRECISION FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() "
                    "AND TABLE_NAME = :t AND COLUMN_NAME = :c"), {"t": table, "c": col}).scalar()
                if p is not None and p < 6:
                    conn.execute(db.text(f"ALTER TABLE {table} MODIFY {col} DATETIME(6) NULL"))


def ensure_columns(table, columns):
    """create_all() does not add new columns to an existing table, so they are added here once."""
    inspector = db.inspect(db.engine)
    existing = {c["name"] for c in inspector.get_columns(table)}
    with db.engine.begin() as conn:
        for name, ddl in columns.items():
            if name not in existing:
                conn.execute(db.text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))


class LearnerCV(db.Model):
    """The learner's own CV (PDF or Word, at most 5 MB), one per learner: uploading a new one replaces the old one.
    Stored encrypted (services/crypto.py). Recruiters who may see the learner's profile can open it; nobody else,
    including administrators, has a screen that shows it."""
    __tablename__ = 'learner_cvs'

    user_id = db.Column(db.String(36), primary_key=True)
    filename = db.Column(db.String(160), nullable=False)
    mime = db.Column(db.String(100), nullable=False)
    size = db.Column(db.Integer, nullable=False)
    sha256 = db.Column(db.String(64), nullable=False)
    encrypted = db.Column(db.Boolean, nullable=False, default=False)
    data = db.deferred(db.Column(db.LargeBinary(length=2 ** 24), nullable=False))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    downloads = db.Column(db.Integer, nullable=False, default=0)

    def to_dict(self):
        return {"filename": self.filename, "mime": self.mime, "size": self.size,
                "uploaded_at": self.uploaded_at.isoformat() if self.uploaded_at else None,
                "downloads": self.downloads or 0}


class MessageReport(db.Model):
    """Safeguarding: a person in a conversation reports one message. Only then can an administrator read that one
    message (and nothing else of the conversation); each opening is written to the audit log."""
    __tablename__ = 'message_reports'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    message_id = db.Column(db.String(36), nullable=False, index=True)
    thread_id = db.Column(db.String(36), nullable=False, index=True)
    reporter_id = db.Column(db.String(36), nullable=False)
    reported_id = db.Column(db.String(36), nullable=False, index=True)
    reason = db.Column(db.String(20), nullable=False)          # harassment | inappropriate | spam | safety | other
    detail = db.Column(EncryptedText, nullable=True)
    status = db.Column(db.String(12), nullable=False, default='open')  # open | upheld | dismissed
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    resolved_at = db.Column(db.DateTime, nullable=True)
    resolved_by = db.Column(db.String(36), nullable=True)

    def to_dict(self):
        iso = lambda d: d.isoformat() if d else None  # noqa: E731
        return {"id": self.id, "message_id": self.message_id, "thread_id": self.thread_id,
                "reporter_id": self.reporter_id, "reported_id": self.reported_id, "reason": self.reason,
                "status": self.status, "created_at": iso(self.created_at), "resolved_at": iso(self.resolved_at)}


class ContactMessage(db.Model):
    """A message from the public Contact page. The text is encrypted at rest; administrators read it in the admin
    console (Feedback > Contact messages) because it is addressed to them."""
    __tablename__ = 'contact_messages'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), nullable=False)
    topic = db.Column(db.String(20), nullable=False)   # general | support | schools | recruiters | privacy | press
    organization = db.Column(db.String(120), nullable=True)
    message = db.Column(EncryptedText, nullable=False)
    user_id = db.Column(db.String(36), nullable=True)
    status = db.Column(db.String(12), nullable=False, default='new')  # new | answered | closed
    reply = db.Column(EncryptedText, nullable=True)  # the administrator's answer, sent by e-mail from the system
    replied_at = db.Column(db.DateTime, nullable=True)
    replied_by = db.Column(db.String(160), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "email": self.email, "topic": self.topic,
                "organization": self.organization, "message": self.message, "user_id": self.user_id,
                "status": self.status, "created_at": self.created_at.isoformat() if self.created_at else None,
                "reply": self.reply, "replied_at": self.replied_at.isoformat() if self.replied_at else None,
                "replied_by": self.replied_by}


class ClassJoinRequest(db.Model):
    """A learner asks a teacher they know (found by exact e-mail or @username) to be added to one of their classes.
    The class code is never shown to the learner: the teacher approves (the learner is enrolled) or declines."""
    __tablename__ = 'class_join_requests'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    learner_id = db.Column(db.String(36), nullable=False, index=True)
    teacher_id = db.Column(db.String(36), nullable=False, index=True)
    class_id = db.Column(db.String(36), nullable=False, index=True)
    message = db.Column(EncryptedText, nullable=True)
    status = db.Column(db.String(12), nullable=False, default='pending')  # pending | approved | declined | cancelled
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    decided_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {"id": self.id, "learner_id": self.learner_id, "teacher_id": self.teacher_id,
                "class_id": self.class_id, "message": self.message, "status": self.status,
                "created_at": self.created_at.isoformat() if self.created_at else None,
                "decided_at": self.decided_at.isoformat() if self.decided_at else None}
