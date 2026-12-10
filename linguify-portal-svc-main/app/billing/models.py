from datetime import datetime
import uuid
from app.models import db


class Subscription(db.Model):
    """A paid plan held by one user (learner, teacher for an institution licence, or recruiter)."""
    __tablename__ = 'subscriptions'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), nullable=False, index=True)
    plan_code = db.Column(db.String(30), nullable=False)
    seats = db.Column(db.Integer, default=1)
    status = db.Column(db.String(20), default='active')       # active | cancelled | expired
    period_start = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    period_end = db.Column(db.DateTime, nullable=False)
    order_id = db.Column(db.String(40), unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Payment(db.Model):
    """One checkout attempt. Only a verified PayHere notification can mark it paid."""
    __tablename__ = 'payments'

    order_id = db.Column(db.String(40), primary_key=True)
    user_id = db.Column(db.String(36), nullable=False, index=True)
    plan_code = db.Column(db.String(30), nullable=False)
    seats = db.Column(db.Integer, default=1)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    currency = db.Column(db.String(3), default='LKR')
    status = db.Column(db.String(20), default='pending')      # pending | paid | failed | cancelled | chargedback
    payhere_payment_id = db.Column(db.String(40))
    method = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime)

    def to_dict(self):
        return {"order_id": self.order_id, "plan_code": self.plan_code, "seats": self.seats,
                "amount": float(self.amount), "currency": self.currency, "status": self.status,
                "created_at": self.created_at.isoformat(), "paid_at": self.paid_at.isoformat() if self.paid_at else None}


class UsageEvent(db.Model):
    """One metered use: an assessment started, or a candidate profile opened by a recruiter."""
    __tablename__ = 'usage_events'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False)
    ref = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)


class AppSetting(db.Model):
    """A setting the administrator changes in the console without a restart (for example the payment mode)."""
    __tablename__ = 'app_settings'

    key = db.Column(db.String(40), primary_key=True)
    value = db.Column(db.String(200), nullable=False)
    updated_by = db.Column(db.String(120))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
