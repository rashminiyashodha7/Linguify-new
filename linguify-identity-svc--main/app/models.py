from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid

db = SQLAlchemy()

LEARNER_ROLES = ('School Student', 'University Student', 'Working Professional')
STAFF_ROLES = ('Teacher', 'Recruiter')
ROLES_ALL = LEARNER_ROLES + STAFF_ROLES + ('Admin',)
GOALS = ('IELTS Exam', 'Working Purpose', 'Interview Preparation', 'General Improvement', 'For School')
GOAL_FOCUS = {'IELTS Exam': 'exam', 'Working Purpose': 'workplace', 'Interview Preparation': 'interview',
              'General Improvement': 'general', 'For School': 'school'}
AUDIENCE = {'School Student': 'secondary', 'University Student': 'tertiary', 'Working Professional': 'workplace'}
WORKPLACE_ROLES = ('University Student', 'Working Professional')
CEFR_LEVELS = ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')
# free mailbox providers: a recruiter writing from one of these cannot show that they belong to the organisation
FREE_MAIL = {"gmail.com", "googlemail.com", "yahoo.com", "ymail.com", "hotmail.com", "outlook.com", "live.com",
             "msn.com", "icloud.com", "me.com", "aol.com", "proton.me", "protonmail.com", "gmx.com", "mail.com",
             "zoho.com", "yandex.com", "rediffmail.com"}


# E-mail the user can switch off (security notices about their own account are always sent)
NOTIFY_DEFAULTS = {"recruiter_requests": True, "request_responses": True, "teacher_messages": True,
                   "product_updates": False}


# Interface preferences (stored per account, see User.ui_prefs)
THEMES = ("light", "dark", "system")
UI_PREF_DEFAULTS = {"theme": "system", "guide_done": False, "feedback_last_asked": None,
                    "feedback_last_given": None, "feedback_dismissals": 0}

# In-app notification kinds (the bell). Every kind is shown in the app; e-mail follows NOTIFY_DEFAULTS.
NOTICE_KINDS = ("welcome", "account", "security", "results", "goal", "recruiter_requests", "request_responses",
                "teacher_messages", "review", "product_updates")


def email_domain(email):
    return str(email or "").rsplit("@", 1)[-1].strip().lower()


def website_host(url):
    from urllib.parse import urlparse
    url = str(url or "").strip().lower()
    if not url:
        return ""
    host = urlparse(url if "//" in url else "//" + url).hostname or ""
    return host[4:] if host.startswith("www.") else host


def domain_matches(email, website):
    """The recruiter's e-mail domain is the organization's website domain (or a subdomain of it)."""
    d, h = email_domain(email), website_host(website)
    if not d or not h or d in FREE_MAIL:
        return False
    return d == h or d.endswith("." + h) or h.endswith("." + d)

# Teachers: Linguify cannot rely on institutional e-mail domains (many Sri Lankan schools have none and teachers
# use personal Gmail accounts), so a teacher is verified in layers (identity proofing in the spirit of NIST
# SP 800-63A, with manual evidence review): (1) the e-mail address is proven with a code, (2) the teacher declares
# the institution, its type, their position and (optionally) a staff ID and a public staff page, (3) automatic
# signals are shown to the administrator (institution e-mail domain, domain = website, institution on the list
# of known Sri Lankan institutions), (4) an administrator checks the evidence (staff page, a call to the
# institution) and approves, and the checks done are stored with the account, (5) a verified teacher sees only
# learners who joined their class with its code, and every approval is in the audit log and can be withdrawn.
TEACHER_INSTITUTION_TYPES = ('school', 'university', 'institute', 'private')
TEACHER_CHECKS = ('staff_page', 'institution_contacted', 'staff_id_seen', 'work_email')
_institutions = None


def institutions():
    """Known Sri Lankan institutions with their web domains (data/institutions_lk.json)."""
    global _institutions
    if _institutions is None:
        import json
        import os
        path = os.getenv("INSTITUTIONS_FILE", os.path.join(os.path.dirname(__file__), "..", "..", "data",
                                                           "institutions_lk.json"))
        try:
            with open(path, encoding="utf-8") as f:
                _institutions = json.load(f).get("institutions", [])
        except (OSError, ValueError):
            _institutions = []
    return _institutions


def known_institution(name, email=None, website=None):
    """The listed institution the teacher's e-mail domain, website or name points to, or None."""
    d, h = email_domain(email), website_host(website)
    low = " ".join(str(name or "").lower().replace(",", " ").split())
    for inst in institutions():
        doms = inst.get("domains", [])
        if any(x and (x == dm or x.endswith("." + dm)) for x in (d, h) for dm in doms):
            return {"name": inst["name"], "type": inst.get("type"), "by": "domain"}
    for inst in institutions():
        names = [inst["name"].lower()] + [a.lower() for a in inst.get("aliases", [])]
        if low and any(low == n or (len(n) > 5 and n in low) for n in names):
            return {"name": inst["name"], "type": inst.get("type"), "by": "name"}
    return None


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
    job_field = db.Column(db.String(80), nullable=True)  # job category for job recommendations (FR13)
    # the role and seniority the learner is aiming for (data/jobs/sl_professional_roles.json ids)
    career_role = db.Column(db.String(60), nullable=True)
    career_tier = db.Column(db.String(20), nullable=True)
    # a teacher's assessment paths (CEFR | IELTS | BOTH), chosen at registration and in Settings
    teaching_pathways = db.Column(db.String(10), nullable=True)
    # the learner's own LinkedIn profile address, shown to recruiters with their spoken-English profile
    linkedin_url = db.Column(db.String(200), nullable=True)

    # Privacy (PDPA No. 9 of 2022): learners are hidden from recruiters until they opt in.
    # School students are treated as minors and can never be listed.
    recruiter_visible = db.Column(db.Boolean, default=False, nullable=False)
    visibility_updated_at = db.Column(db.DateTime, nullable=True)

    # Goal set by the learner before the dashboard (registration, then /goal): what for, which level by when
    goal = db.Column(db.String(40), nullable=True)            # one of GOALS
    target_level = db.Column(db.String(2), nullable=True)     # CEFR level the learner aims for
    target_date = db.Column(db.Date, nullable=True)
    goal_set_at = db.Column(db.DateTime, nullable=True)
    # PDPA No. 9 of 2022: a parent or guardian agrees for a learner under 18 (school students)
    guardian_consent_at = db.Column(db.DateTime, nullable=True)
    # Shareable profile link (e.g. for LinkedIn), opt-in, adults only; the token is the whole address
    share_token = db.Column(db.String(40), nullable=True, index=True)  # legacy single link (moved to share_grants)
    share_settings = db.Column(db.JSON, nullable=True)  # show_sessions: recruiters (portal) may open session reports

    # Recruiter's organisation. An administrator verifies it (business registration, website, work e-mail) before
    # the recruiter can contact learners: learners see the verified badge, which separates real offers from scams.
    org_name = db.Column(db.String(120), nullable=True)
    org_website = db.Column(db.String(200), nullable=True)
    org_registration = db.Column(db.String(60), nullable=True)
    org_submitted_at = db.Column(db.DateTime, nullable=True)
    org_verified_at = db.Column(db.DateTime, nullable=True)
    org_verified_by = db.Column(db.String(36), nullable=True)
    # A teacher's workplace (the same org_* fields: institution name, its website, staff ID or teacher registration
    # number) and the details an administrator checks before approving: institution type, position, a staff page
    # that lists the teacher, and the teacher's declaration (see TEACHER_VERIFICATION below)
    staff_details = db.Column(db.JSON, nullable=True)

    # Account settings: a unique username (sign-in with it, shown as @username), a short headline and bio,
    # the institution of a teacher, a profile photo (re-encoded 256 x 256 WebP, metadata removed), e-mail
    # preferences, and the token version that ends every session when raised (password change, sign out everywhere)
    username = db.Column(db.String(30), nullable=True, unique=True)
    headline = db.Column(db.String(120), nullable=True)
    bio = db.Column(db.String(500), nullable=True)
    institution = db.Column(db.String(120), nullable=True)
    avatar = db.deferred(db.Column(db.LargeBinary(length=2 ** 24), nullable=True))
    avatar_version = db.Column(db.String(16), nullable=True)
    token_version = db.Column(db.Integer, default=0, nullable=False)
    notify_prefs = db.Column(db.JSON, nullable=True)
    password_changed_at = db.Column(db.DateTime, nullable=True)
    # interface preferences that follow the account to every device: theme (light | dark | system), whether the
    # first-visit guide was seen, and when the feedback request was last shown or answered (see UI_PREF_KEYS)
    ui_prefs = db.Column(db.JSON, nullable=True)

    # Class enrollments for students
    enrollments = db.relationship('ClassEnrollment', backref='user', lazy=True)

    @property
    def can_share_with_recruiters(self):
        return self.role in ('University Student', 'Working Professional')

    @property
    def audience(self):
        """Learner category (thesis: secondary and tertiary learners, and working professionals)."""
        return AUDIENCE.get(self.role)

    @property
    def focus(self):
        return GOAL_FOCUS.get(self.goal)

    @property
    def workplace_track(self):
        """The workplace / interview track is offered to adults only, and suggested for work and interview goals."""
        return {"available": self.role in WORKPLACE_ROLES,
                "suggested": self.role in WORKPLACE_ROLES and self.goal in ("Working Purpose", "Interview Preparation")}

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
            "status": self.status,
            "job_field": self.job_field,
            "career_role": self.career_role,
            "career_tier": self.career_tier,
            "teaching_pathways": (self.teaching_pathways or 'BOTH') if self.role == 'Teacher' else None,
            "linkedin_url": self.linkedin_url,
            "goal": self.goal,
            "focus": self.focus,
            "audience": self.audience,
            "target_level": self.target_level,
            "target_date": self.target_date.isoformat() if self.target_date else None,
            "goal_set_at": self.goal_set_at.isoformat() if self.goal_set_at else None,
            "guardian_consent": self.guardian_consent_at is not None,
            "workplace_track": self.workplace_track,
            "share_enabled": bool(self.share_token),
            # the learner lets recruiters (portal) open the full session reports (off by default)
            "share_sessions": bool((self.share_settings or {}).get("show_sessions")),
            "organisation": self.organisation,
            "username": self.username, "headline": self.headline, "bio": self.bio, "institution": self.institution,
            "avatar_version": self.avatar_version,
            "notify": self.notifications,
            "ui_prefs": self.ui_preferences,
        }

    @property
    def ui_preferences(self):
        return {**UI_PREF_DEFAULTS, **{k: v for k, v in (self.ui_prefs or {}).items() if k in UI_PREF_DEFAULTS}}

    @property
    def notifications(self):
        return {**NOTIFY_DEFAULTS, **(self.notify_prefs or {})}

    @property
    def organisation(self):
        """A recruiter's organization or a teacher's institution, and how far it is verified (None otherwise)."""
        if self.role not in ('Recruiter', 'Teacher'):
            return None
        out = {"name": self.org_name, "website": self.org_website, "registration": self.org_registration,
               "submitted": self.org_submitted_at is not None, "verified": self.org_verified_at is not None,
               "verified_at": self.org_verified_at.isoformat() if self.org_verified_at else None,
               "work_email": email_domain(self.email) not in FREE_MAIL,
               "domain_match": domain_matches(self.email, self.org_website)}
        if self.role == 'Teacher':
            d = self.staff_details or {}
            out.update({"kind": "institution", "type": d.get("type"), "position": d.get("position"),
                        "staff_page": d.get("staff_page"), "declared_at": d.get("declared_at"),
                        "known": known_institution(self.org_name, self.email, self.org_website),
                        "checks": d.get("checks") or {}})
        return out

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


# One person, one account: an e-mail address (whatever its letter case) can belong to one account of one role only.
# Gmail ignores dots and anything after "+" in the name, and googlemail.com is gmail.com, so john.doe@gmail.com,
# johndoe+work@gmail.com and JohnDoe@googlemail.com are the same mailbox and count as the same address.
GMAIL_DOMAINS = ('gmail.com', 'googlemail.com')


def mailbox_key(email):
    e = (email or '').strip().lower()
    local, _, domain = e.partition('@')
    if domain in GMAIL_DOMAINS:
        return local.split('+')[0].replace('.', '') + '@gmail.com'
    return e


def email_in_use(email, exclude_id=None):
    """True when another account already uses this e-mail address (or the same Gmail mailbox)."""
    e = (email or '').strip().lower()
    q = User.query.filter(db.func.lower(User.email) == e)
    if exclude_id:
        q = q.filter(User.id != exclude_id)
    if q.first():
        return True
    if e.partition('@')[2] in GMAIL_DOMAINS:
        key = mailbox_key(e)
        others = User.query.filter(db.or_(User.email.ilike('%@gmail.com'), User.email.ilike('%@googlemail.com'))).all()
        return any(mailbox_key(u.email) == key and u.id != exclude_id for u in others)
    return False


class AdminAudit(db.Model):
    """Activity log: one row for every administrator action (approve, suspend, role or plan change, erasure...)."""
    __tablename__ = 'admin_audit'

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.String(36), nullable=True, index=True)
    actor_email = db.Column(db.String(120), nullable=True)
    action = db.Column(db.String(40), nullable=False, index=True)
    target_id = db.Column(db.String(64), nullable=True, index=True)
    target_email = db.Column(db.String(120), nullable=True)  # cleared when that user is erased (PDPA)
    detail = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return {"id": self.id, "actor_id": self.actor_id, "actor_email": self.actor_email, "action": self.action,
                "target_id": self.target_id, "target_email": self.target_email, "detail": self.detail or {},
                "created_at": self.created_at.isoformat() if self.created_at else None}


SHARE_SCOPE_DEFAULTS = {"show_name": True, "show_workplace": True, "show_criteria": True, "show_sessions": False}
SHARE_PURPOSES = ('public', 'application')


class ShareGrant(db.Model):
    """One purpose-bound share of a learner's speaking evidence (contextual integrity: each flow has a purpose,
    an audience, a scope and an end). 'public': the link for a CV or LinkedIn, levels only by default.
    'application': for one employer, usually with the full reports, ending after a set number of days.
    Every grant can be revoked at once; its views are logged for the learner (ShareView)."""
    __tablename__ = 'share_grants'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), nullable=False, index=True)
    token = db.Column(db.String(40), nullable=False, unique=True, index=True)
    purpose = db.Column(db.String(12), nullable=False, default='public')
    label = db.Column(db.String(120), nullable=True)
    audience = db.Column(db.String(120), nullable=True)  # the organisation an application grant is for
    scope = db.Column(db.JSON, nullable=True)
    is_primary = db.Column(db.Boolean, default=False, nullable=False)  # the CV / LinkedIn link of /share
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)
    views = db.Column(db.Integer, default=0, nullable=False)
    last_viewed_at = db.Column(db.DateTime, nullable=True)

    @property
    def settings(self):
        return {**SHARE_SCOPE_DEFAULTS, **(self.scope or {})}

    @property
    def status(self):
        if self.revoked_at:
            return 'revoked'
        if self.expires_at and self.expires_at < datetime.utcnow():
            return 'expired'
        return 'active'

    def to_dict(self):
        iso = lambda d: d.isoformat() if d else None  # noqa: E731
        return {"id": self.id, "token": self.token, "path": f"/p/{self.token}", "purpose": self.purpose,
                "label": self.label, "audience": self.audience, "settings": self.settings,
                "primary": bool(self.is_primary), "status": self.status, "created_at": iso(self.created_at),
                "expires_at": iso(self.expires_at), "revoked_at": iso(self.revoked_at), "views": self.views or 0,
                "last_viewed_at": iso(self.last_viewed_at)}


class ShareView(db.Model):
    """Access log of a share grant: what was opened, when, and by which signed-in recruiter (if any)."""
    __tablename__ = 'share_views'

    id = db.Column(db.Integer, primary_key=True)
    grant_id = db.Column(db.String(36), nullable=False, index=True)
    viewer_id = db.Column(db.String(36), nullable=True)
    viewer_name = db.Column(db.String(120), nullable=True)
    viewer_org = db.Column(db.String(120), nullable=True)
    viewer_org_verified = db.Column(db.Boolean, default=False, nullable=False)
    what = db.Column(db.String(20), nullable=False)  # profile | history | session | pdf | verify
    viewed_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return {"what": self.what, "viewer": self.viewer_name, "organisation": self.viewer_org,
                "organisation_verified": bool(self.viewer_org_verified), "signed_in": self.viewer_id is not None,
                "viewed_at": self.viewed_at.isoformat() if self.viewed_at else None}


class LoginEvent(db.Model):
    """Sign-in history the user sees under Security: when, from which browser, and failed attempts. The IP
    address is kept shortened (last part removed) as the minimum needed to recognise an unfamiliar sign-in."""
    __tablename__ = 'login_events'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), nullable=False, index=True)
    at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    ip = db.Column(db.String(64), nullable=True)
    agent = db.Column(db.String(160), nullable=True)
    success = db.Column(db.Boolean, default=True, nullable=False)
    method = db.Column(db.String(12), nullable=True)  # email | username

    def to_dict(self):
        return {"at": self.at.isoformat() if self.at else None, "ip": self.ip, "agent": self.agent,
                "success": bool(self.success), "method": self.method}


class Notification(db.Model):
    """One in-app notice for one user (the bell in the top bar). Kept for 90 days; the newest 50 are shown."""
    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), nullable=False, index=True)
    kind = db.Column(db.String(30), nullable=False, default='account')
    title = db.Column(db.String(150), nullable=False)
    body = db.Column(db.String(500), nullable=True)
    path = db.Column(db.String(200), nullable=True)  # where the notice leads inside the app
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    read_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {"id": self.id, "kind": self.kind, "title": self.title, "body": self.body, "path": self.path,
                "created_at": self.created_at.isoformat() + "Z" if self.created_at else None,
                "read": self.read_at is not None}


class Feedback(db.Model):
    """A star rating (1-5) with an optional short comment, given from the occasional prompt or from Settings."""
    __tablename__ = 'feedback'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), nullable=True, index=True)
    role = db.Column(db.String(40), nullable=True)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.String(1000), nullable=True)
    context = db.Column(db.String(40), nullable=True)  # after_assessment | settings | periodic
    page = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    status = db.Column(db.String(12), nullable=False, default='new')  # new | read | done

    def to_dict(self, with_user=None):
        d = {"id": self.id, "role": self.role, "rating": self.rating, "comment": self.comment,
             "context": self.context, "page": self.page, "status": self.status,
             "created_at": self.created_at.isoformat() + "Z" if self.created_at else None}
        if with_user is not None:
            d["user"] = with_user
        return d


def add_notice(user_id, kind, title, body=None, path=None):
    """Adds an in-app notice (the caller commits). Paths must stay inside the app."""
    if not user_id:
        return None
    n = Notification(user_id=user_id, kind=kind if kind in NOTICE_KINDS else 'account', title=str(title)[:150],
                     body=str(body)[:500] if body else None,
                     path=path if str(path or '').startswith('/') and not str(path).startswith('//') else None)
    db.session.add(n)
    return n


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