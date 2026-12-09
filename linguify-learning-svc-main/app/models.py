from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid

db = SQLAlchemy()

class Progress(db.Model):
    __tablename__ = 'user_progress'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), nullable=False, index=True)
    session_id = db.Column(db.String(36), nullable=False, index=True)
    part = db.Column(db.String(10), nullable=True) # part_1, part_2 or part_3
    score = db.Column(db.Float, nullable=False)
    pathway = db.Column(db.String(10), nullable=False) # IELTS or CEFR
    weakness = db.Column(db.Text, nullable=False) # AI-identified gap
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    # Full score record (S6): criterion scores, rule metrics and the evidence behind the score, so a result can
    # be explained, reviewed, appealed and analysed (per-criterion progress, agreement studies)
    criteria = db.Column(db.JSON, nullable=True)
    metrics = db.Column(db.JSON, nullable=True)
    question = db.Column(db.Text, nullable=True)
    transcript = db.Column(db.Text, nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    next_step = db.Column(db.Text, nullable=True)
    flags = db.Column(db.JSON, nullable=True)
    audit = db.Column(db.JSON, nullable=True)  # model, prompt version, ASR model, question source
    score_spread = db.Column(db.Float, nullable=True)  # disagreement between the assessor runs

    # Human in the loop: flagged answers wait for a teacher, whose score then replaces the AI score
    needs_review = db.Column(db.Boolean, default=False, nullable=False)
    reviewed_score = db.Column(db.Float, nullable=True)
    reviewed_by = db.Column(db.String(36), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    review_note = db.Column(db.Text, nullable=True)
    review_detail = db.Column(db.JSON, nullable=True)  # reviewer's name, the review request and class it came from

    # Coaching (corrections verified against the transcript, model answer, vocabulary, delivery profile)
    coaching = db.Column(db.JSON, nullable=True)

    @property
    def effective_score(self):
        return self.reviewed_score if self.reviewed_score is not None else self.score

class Roadmap(db.Model):
    __tablename__ = 'user_roadmaps'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), nullable=False, unique=True)
    tasks_json = db.Column(db.JSON, nullable=False) # The 5-day plan
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class LevelEvent(db.Model):
    """Decision log of the level policy: what the system concluded about a learner after each assessment
    (placement, level up or down, drop detected, recovered) and the evidence it used, as it was at the time.
    Later teacher reviews can change the replayed history; this table keeps what the questions were based on."""
    __tablename__ = 'level_events'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), nullable=False, index=True)
    session_id = db.Column(db.String(36), nullable=True)
    event = db.Column(db.String(20), nullable=False)
    from_level = db.Column(db.String(2), nullable=True)
    to_level = db.Column(db.String(2), nullable=True)
    detail = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {"event": self.event, "from": self.from_level, "to": self.to_level, "session_id": self.session_id,
                "detail": self.detail, "date": self.created_at.isoformat() if self.created_at else None}


class Credential(db.Model):
    """A signed statement of a learner's speaking evidence at one moment: the profile credential the learner adds
    to a CV or LinkedIn, or the document credential printed on a PDF report. Anyone can check it with its code
    (/verify/<code>): the stored, signed content is shown, so an edited PDF is detected, and a revoked or expired
    credential says so."""
    __tablename__ = 'credentials'
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    code = db.Column(db.String(20), nullable=False, unique=True, index=True)
    user_id = db.Column(db.String(36), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False)  # profile | session_report | progress_report
    recipient = db.Column(db.String(160), nullable=True)
    payload_json = db.Column(db.Text, nullable=False)  # the exact signed bytes (canonical JSON)
    signature = db.Column(db.String(200), nullable=False)
    key_id = db.Column(db.String(40), nullable=False)
    issued_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)

    @property
    def status(self):
        if self.revoked_at:
            return "revoked"
        if self.expires_at and self.expires_at < datetime.utcnow():
            return "expired"
        return "valid"


NEW_PROGRESS_COLUMNS = {
    "coaching": "JSON NULL",
    "part": "VARCHAR(10) NULL",
    "criteria": "JSON NULL", "metrics": "JSON NULL", "question": "TEXT NULL", "transcript": "TEXT NULL",
    "feedback": "TEXT NULL", "next_step": "TEXT NULL", "flags": "JSON NULL", "audit": "JSON NULL",
    "score_spread": "FLOAT NULL", "needs_review": "BOOLEAN NOT NULL DEFAULT 0", "reviewed_score": "FLOAT NULL",
    "reviewed_by": "VARCHAR(36) NULL", "reviewed_at": "DATETIME NULL", "review_note": "TEXT NULL",
    "review_detail": "JSON NULL",
}


def ensure_columns(table, columns):
    """create_all() does not add new columns to an existing table, so they are added here once."""
    inspector = db.inspect(db.engine)
    existing = {c["name"] for c in inspector.get_columns(table)}
    with db.engine.begin() as conn:
        for name, ddl in columns.items():
            if name not in existing:
                conn.execute(db.text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))

