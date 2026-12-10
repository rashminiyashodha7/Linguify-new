import secrets
from flask import Blueprint, request, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from app.models import (db, User, ClassEnrollment, AdminAudit, LEARNER_ROLES, STAFF_ROLES, ROLES_ALL, GOALS,
                        CEFR_LEVELS, ShareGrant, ShareView, SHARE_SCOPE_DEFAULTS, SHARE_PURPOSES, LoginEvent,
                        email_in_use)
from app.services.pathway_logic import determine_pathway
from flask_mail import Message
import jwt, datetime, os, json
from urllib.request import Request, urlopen
from urllib.error import URLError
from app.utils.auth_check import internal_only, internal_headers, is_internal

auth_bp = Blueprint('auth', __name__)
PORTAL_SVC = os.getenv("PORTAL_SVC_URL", "http://127.0.0.1:5005")
ROLES = list(LEARNER_ROLES + STAFF_ROLES)  # roles anyone may register for; never Admin
LANGUAGES = ('en', 'si', 'ta')
STAFF_APPROVAL_REQUIRED = os.getenv("STAFF_APPROVAL_REQUIRED", "true").lower() == "true"
TEACHING_PATHWAYS = ('CEFR', 'IELTS', 'BOTH')
MAX_OTP_ATTEMPTS = 5
OTP_RESEND_SECONDS = 60
OTP_KEEP = 3  # the last three codes sent to an address are all accepted until each expires
import threading
_OTP_LOCK = threading.Lock()

@auth_bp.route('/send-otp', methods=['POST'])
def send_otp():
    data = request.get_json() or {}
    email = data.get('email', '').strip().lower()

    if not email:
        return jsonify({"error": "Email is required"}), 400

    # The password is checked on the first step, before a code is sent, so a learner never finds out at the end
    # that it is too weak (it is checked again when the account is created)
    if data.get('password') is not None:
        from app.routes.account_routes import password_problem
        problem = password_problem(data.get('password'), email=email)
        if problem:
            return jsonify({"error": problem, "code": "weak_password"}), 400

    # One e-mail, one account: refused before a code is sent, whatever role is chosen now
    if email_in_use(email):
        return jsonify({"error": "This e-mail address already has a Linguify account. Sign in instead, or use another "
                                 "address (one e-mail can have only one account type).", "code": "email_taken"}), 409

    # Limit how often a code can be sent to one address, so the endpoint cannot be used to flood a mailbox. The lock
    # makes two requests at the same moment (a double tap) produce one code, not two codes of which one is wrong.
    with _OTP_LOCK:
        previous = current_app.otp_store.get(email)
        now = datetime.datetime.utcnow()
        if previous and (now - previous['sent']).total_seconds() < OTP_RESEND_SECONDS:
            return jsonify({"error": "Please wait a minute before requesting another code"}), 429

        # Generate 6-digit OTP with a cryptographically secure generator
        otp = f"{secrets.randbelow(900000) + 100000}"

        # A new code does not cancel the earlier ones: e-mails can arrive late or out of order, and a learner who
        # pressed "Resend" often types the code from the first e-mail. Every code keeps its own 10-minute expiry;
        # the last OTP_KEEP codes are accepted. Wrong guesses are counted across all of them.
        codes = [c for c in (previous or {}).get('codes', []) if c['expires'] > now][-(OTP_KEEP - 1):]
        codes.append({'otp': otp, 'expires': now + datetime.timedelta(minutes=10)})
        current_app.otp_store[email] = {
            'otp': otp,
            'codes': codes,
            'expires': max(c['expires'] for c in codes),
            'sent': now,
            'attempts': (previous or {}).get('attempts', 0) if codes[:-1] else 0,
        }

    # Send the verification e-mail from the system mailbox (app/services/mailer.py)
    from app.services import mailer
    try:
        sent = mailer.send(email, "Your Linguify verification code",
                           ["Welcome to Linguify. Enter this code on the sign-up page to confirm your e-mail address.",
                            "The code expires in 10 minutes. If you did not start creating a Linguify account, you "
                            "can ignore this message: no account is created without the code."],
                           code=otp, reason="You receive this because someone entered this address on the Linguify "
                                            "sign-up page.", raise_errors=True)
        if not sent:
            print(f"[MAIL MOCK] sign-up code for {email}: {otp}")
        return jsonify({"message": "Verification code sent to your email"}), 200
    except Exception as e:  # noqa: BLE001
        # the code that could not be sent is withdrawn; earlier codes that were delivered stay valid
        stored = current_app.otp_store.get(email)
        if stored:
            stored['codes'] = [c for c in stored.get('codes', []) if c['otp'] != otp]
            if stored['codes']:
                stored['otp'], stored['sent'] = stored['codes'][-1]['otp'], now - datetime.timedelta(seconds=OTP_RESEND_SECONDS)
            else:
                current_app.otp_store.pop(email, None)
        print("Mail error:", str(e))
        return jsonify({"error": "Failed to send email. Ensure the address is valid."}), 400

def _otp_problem(email, entered):
    """Checks a sign-up code without using it up. Returns (message, code) or None when the code is right.
    Wrong guesses count; after MAX_OTP_ATTEMPTS the code is discarded."""
    entered = ''.join(ch for ch in str(entered or '') if ch.isdigit())  # "123 456" or "123-456" pasted from mail
    stored = current_app.otp_store.get(email)
    if not stored:
        return "This code is no longer valid. Please request a new code.", "missing"
    now = datetime.datetime.utcnow()
    if now > stored['expires']:
        current_app.otp_store.pop(email, None)
        return "This code has expired. Please request a new code.", "expired"
    valid = [c['otp'] for c in stored.get('codes', [{'otp': stored['otp'], 'expires': stored['expires']}]) if c['expires'] >= now]
    # compare with every valid code (no early exit, so the time taken does not reveal anything)
    matched = False
    for code in valid:
        matched = secrets.compare_digest(code, entered.ljust(6)[:6]) | matched
    if len(entered) != 6 or not matched:
        stored['attempts'] = stored.get('attempts', 0) + 1
        if stored['attempts'] >= MAX_OTP_ATTEMPTS:
            current_app.otp_store.pop(email, None)
            return "Too many wrong codes. Please request a new code.", "locked"
        return "That code is not right. Check the latest e-mail from Linguify and try again.", "wrong"
    return None


@auth_bp.route('/check-otp', methods=['POST'])
def check_otp():
    """Step 2 of sign-up: confirms the code at once (it is used up only when the account is created)."""
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    problem = _otp_problem(email, data.get('otp'))
    if problem:
        return jsonify({"error": problem[0], "code": problem[1]}), 400
    return jsonify({"ok": True}), 200


@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    email = data.get('email', '').strip().lower()
    otp_entered = ''.join(ch for ch in str(data.get('otp') or '') if ch.isdigit())

    if not email or not data.get('password') or not data.get('role') or not otp_entered:
        return jsonify({"error": "Missing required fields or OTP"}), 400

    if data['role'] not in ROLES:
        return jsonify({"error": "Unknown role"}), 400
    from app.routes.account_routes import password_problem
    problem = password_problem(data['password'], email=email)  # NIST SP 800-63B: length and common passwords
    if problem:
        return jsonify({"error": problem}), 400

    # Check the code first, but use it up only once every other check has passed (a teacher who forgot a field
    # can correct it without waiting for a new code)
    problem = _otp_problem(email, otp_entered)
    if problem:
        return jsonify({"error": problem[0], "code": problem[1]}), 400

    pathway = determine_pathway(data.get('goal'))
    # PDPA (No. 9 of 2022): a school student is treated as a minor, so a parent or guardian must agree
    if data['role'] == 'School Student' and data.get('guardian_consent') is not True:
        return jsonify({"error": "A parent or guardian must agree before a school student can register.",
                        "code": "guardian_consent"}), 400
    if email_in_use(email):
        return jsonify({"error": "This e-mail address already has a Linguify account. Sign in instead, or use another "
                                 "address (one e-mail can have only one account type).", "code": "email_taken"}), 409
    # Teacher and recruiter accounts see learner data, so an administrator approves them first
    staff = data['role'] in STAFF_ROLES and STAFF_APPROVAL_REQUIRED
    user = User(
        email=email,
        password_hash=generate_password_hash(data['password']),
        role=data['role'],
        pathway=pathway,
        is_verified=True,
        status='pending' if staff else 'active',
        full_name=(data.get('full_name') or '').strip()[:120] or None,
        country=(data.get('country') or '').strip()[:60] or None,
        ui_language=data.get('ui_language') if data.get('ui_language') in LANGUAGES else None,
        goal=data.get('goal') if data.get('goal') in GOALS else None,
        guardian_consent_at=datetime.datetime.utcnow() if data['role'] == 'School Student' else None
    )
    if data['role'] == 'Teacher':
        problem = _apply_institution(user, data.get('institution_details'), first=True)
        if problem:
            return jsonify({"error": problem, "field": "institution"}), 400
        # which assessments the teacher works with: CEFR levels, IELTS bands or both
        tp = str(data.get('teaching_pathways') or 'BOTH').upper()
        if tp not in TEACHING_PATHWAYS:
            return jsonify({"error": "Choose CEFR, IELTS or both.", "field": "teaching_pathways"}), 400
        user.teaching_pathways = tp
        user.pathway = 'IELTS' if tp == 'IELTS' else 'CEFR'
    if data['role'] == 'Recruiter':
        # the organisation an administrator verifies before the recruiter may contact learners
        org = data.get('organisation') if isinstance(data.get('organisation'), dict) else {}
        user.org_name = (org.get('name') or '').strip()[:120] or None
        user.org_website = (org.get('website') or '').strip()[:200] or None
        user.org_registration = (org.get('registration') or '').strip()[:60] or None
        if user.org_name:
            user.org_submitted_at = datetime.datetime.utcnow()
    current_app.otp_store.pop(email, None)  # every check passed: the code is used up now
    db.session.add(user)
    db.session.flush()
    from app.models import add_notice
    if data['role'] in STAFF_ROLES:
        notify_admins(user, "registered and sent")
    if staff:
        add_notice(user.id, 'account', 'Welcome to Linguify',
                   'Your account is waiting for an administrator to approve it. We will let you know here and by '
                   'e-mail.', None)
    else:
        add_notice(user.id, 'welcome', 'Welcome to Linguify',
                   'Start with your first speaking assessment: three short parts, about 10 minutes. Your level, '
                   'a clear explanation and your next steps follow.', '/speaking-room')
    db.session.commit()

    if staff:
        return jsonify({"pending": True, "user": user.to_dict(),
                        "message": "Your account was created and is waiting for approval by an administrator."}), 201
    return jsonify({"token": _token_for(user), "user": user.to_dict()}), 201


def _apply_institution(user, d, first=False):
    """A teacher's workplace: institution name and type, their position, and optional evidence (institution
    website, a public staff page that lists them, staff ID or teacher registration number). Returns an error
    message or None. Changing the details of a verified teacher asks for verification again."""
    from app.models import TEACHER_INSTITUTION_TYPES
    d = d if isinstance(d, dict) else {}
    name = (d.get('name') or '').strip()[:120]
    kind = d.get('type') if d.get('type') in TEACHER_INSTITUTION_TYPES else None
    position = (d.get('position') or '').strip()[:80]
    website = (d.get('website') or '').strip()[:200]
    staff_page = (d.get('staff_page') or '').strip()[:300]
    staff_id = (d.get('staff_id') or '').strip()[:60]
    if not name or not kind or not position:
        return "Give your school or university, its type and your position."
    for url in (website, staff_page):
        if url and not url.lower().startswith(('http://', 'https://')) and '.' not in url:
            return "Enter web addresses in full, for example https://www.school.lk"
    if d.get('declaration') is not True and first:
        return "Confirm that you teach at this institution."
    old = (user.org_name, user.org_website, user.org_registration, (user.staff_details or {}).get('position'))
    user.org_name, user.org_website, user.org_registration = name, website or None, staff_id or None
    user.institution = name
    details = dict(user.staff_details or {})
    details.update({"type": kind, "position": position, "staff_page": staff_page or None})
    if first or d.get('declaration') is True:
        details["declared_at"] = datetime.datetime.utcnow().isoformat() + "Z"
    user.staff_details = details
    if first or old != (name, website or None, staff_id or None, position):
        user.org_submitted_at = datetime.datetime.utcnow()
        if not first and user.org_verified_at:
            user.org_verified_at, user.org_verified_by = None, None
    return None


def _token_for(user):
    return jwt.encode({
        'user_id': user.id,
        'role': user.role,
        'pathway': user.pathway,
        'tv': user.token_version or 0,  # raised to end every session (password change, sign out everywhere)
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
    }, os.getenv('JWT_SECRET_KEY'), algorithm='HS256')

# @auth_bp.route('/register', methods=['POST'])
# def register():
#     data = request.get_json() or {}
    
#     if not data.get('email') or not data.get('password') or not data.get('role'):
#         return jsonify({"error": "Missing required fields"}), 400

#     if User.query.filter_by(email=data['email']).first():
#         return jsonify({"error": "Exists"}), 409
    
#     pathway = determine_pathway(data.get('goal'))
#     user = User(
#         email=data['email'], 
#         password_hash=generate_password_hash(data['password']),
#         role=data['role'], 
#         pathway=pathway
#     )
#     db.session.add(user)
#     db.session.commit()
    
#     # Generate token immediately upon registration
#     token = jwt.encode({
#         'user_id': user.id, 
#         'role': user.role, 
#         'pathway': user.pathway,
#         'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
#     }, os.getenv('JWT_SECRET_KEY'), algorithm='HS256')

#     return jsonify({"token": token, "user": user.to_dict()}), 201

# sign-in throttling (OWASP ASVS anti-automation): after LOGIN_MAX_FAILURES failed attempts for one account or
# address within LOGIN_WINDOW minutes, further attempts wait until the window has passed
LOGIN_MAX_FAILURES = 10
LOGIN_WINDOW = 15
_failures = {}


def _throttled(key):
    now = datetime.datetime.utcnow()
    recent = [t for t in _failures.get(key, []) if (now - t).total_seconds() < LOGIN_WINDOW * 60]
    _failures[key] = recent
    return len(recent) >= LOGIN_MAX_FAILURES


@auth_bp.route('/login', methods=['POST'])
def login():
    """Sign in with the e-mail address or the @username, and the password."""
    from app.routes.account_routes import record_login
    data = request.get_json() or {}
    ident = (data.get('email') or data.get('username') or '').strip().lower()
    # Fix (D10): missing credentials return 400 instead of a server error
    if not ident or not data.get('password'):
        return jsonify({"error": "Email and password are required"}), 400
    if _throttled(ident):
        return jsonify({"error": f"Too many failed attempts. Try again in {LOGIN_WINDOW} minutes.",
                        "code": "throttled"}), 429
    method = 'email' if '@' in ident.lstrip('@') else 'username'  # "@name" and "name" are usernames
    user = User.query.filter_by(email=ident).first() if method == 'email' else         User.query.filter(db.func.lower(User.username) == ident.lstrip('@')).first()
    if user and check_password_hash(user.password_hash, data.get('password')):
        if user.status == 'pending':
            return jsonify({"error": "Your account is waiting for approval by an administrator.",
                            "code": "pending"}), 403
        if user.status == 'suspended':
            return jsonify({"error": "This account has been suspended. Please contact support.",
                            "code": "suspended"}), 403
        user.last_login_at = datetime.datetime.utcnow()
        record_login(user, True, method)
        _failures.pop(ident, None)
        db.session.commit()
        return jsonify({"token": _token_for(user), "user": user.to_dict()})
    _failures.setdefault(ident, []).append(datetime.datetime.utcnow())
    if user:
        record_login(user, False, method)  # the owner sees failed attempts under Security
        db.session.commit()
    return jsonify({"error": "Invalid email or password"}), 401

# Endpoint for students to join a teacher's classroom via class_code
@auth_bp.route('/join-class', methods=['POST'])
def join_class():
    me = _token_user()
    if not me:
        return jsonify({"error": "Invalid or expired token"}), 401
    if me.role not in LEARNER_ROLES:
        return jsonify({"error": "Only learner accounts can join a class."}), 403
    user_id = me.id

    data = request.get_json() or {}
    class_code = data.get("class_code")
    if not class_code:
        return jsonify({"error": "Class code is required"}), 400

    clean_code = class_code.strip().upper()

    # Fix (D11): only codes of existing classrooms can be joined
    try:
        req = Request(f"{PORTAL_SVC}/internal/class-exists/{clean_code}", headers=internal_headers())
        with urlopen(req, timeout=10) as check:
            exists = json.load(check).get("exists")
        if not exists:
            return jsonify({"error": "Class code not found"}), 404
    except (URLError, ValueError):
        return jsonify({"error": "Class service unavailable, please try again"}), 503

    # Prevent duplicate enrollments
    existing = ClassEnrollment.query.filter_by(user_id=user_id, class_code=clean_code).first()
    if existing:
        return jsonify({"message": "Already enrolled", "enrollment": existing.to_dict()}), 200

    enrollment = ClassEnrollment(user_id=user_id, class_code=clean_code)
    db.session.add(enrollment)
    db.session.commit()

    return jsonify({"message": "Enrolled successfully", "enrollment": enrollment.to_dict()}), 201


@auth_bp.route('/leave-class', methods=['POST'])
def leave_class():
    """The learner leaves a class: the teacher no longer sees their results (consent can be withdrawn)."""
    me = _token_user()
    if not me:
        return jsonify({"error": "Invalid or expired token"}), 401
    code = str((request.get_json() or {}).get("class_code") or "").strip().upper()
    gone = ClassEnrollment.query.filter_by(user_id=me.id, class_code=code).delete()
    db.session.commit()
    return (jsonify({"message": "You left the class."}), 200) if gone else (jsonify({"error": "Not found"}), 404)

def _token_user():
    parts = request.headers.get("Authorization", "").split()
    if len(parts) != 2 or parts[0] != "Bearer":
        return None
    try:
        payload = jwt.decode(parts[1], os.getenv('JWT_SECRET_KEY'), algorithms=['HS256'])
    except jwt.InvalidTokenError:
        return None
    user = User.query.get(payload.get('user_id'))
    if not user or int(payload.get('tv', 0)) != (user.token_version or 0) or user.status != 'active':
        return None  # signed out everywhere, password changed, or the account is suspended
    return user


@auth_bp.route('/privacy', methods=['GET', 'PUT'])
def privacy():
    """The learner decides whether recruiters may see their profile (opt-in, off by default).
    School students are treated as minors and cannot be listed for recruiters."""
    user = _token_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if request.method == 'PUT':
        data = request.get_json() or {}
        if 'recruiter_visible' in data:
            wanted = bool(data.get('recruiter_visible'))
            if wanted and not user.can_share_with_recruiters:
                return jsonify({"error": "School student profiles are never shown to recruiters."}), 403
            user.recruiter_visible = wanted
            user.visibility_updated_at = datetime.datetime.utcnow()
        if 'share_sessions' in data:
            # the full session reports (answers, corrections): a separate, explicit choice
            if data.get('share_sessions') and not user.can_share_with_recruiters:
                return jsonify({"error": "School student profiles are never shown to recruiters."}), 403
            user.share_settings = {**_settings(user), "show_sessions": bool(data.get('share_sessions'))}
        db.session.commit()
    return jsonify({"recruiter_visible": bool(user.recruiter_visible),
                    "share_sessions": bool(_settings(user)["show_sessions"]),
                    "can_share": user.can_share_with_recruiters,
                    "updated_at": user.visibility_updated_at.isoformat() if user.visibility_updated_at else None}), 200


GOAL_MAX_DAYS = 3 * 365


@auth_bp.route('/goal', methods=['GET', 'PUT'])
def learner_goal():
    """The learner's own goal, set before the dashboard and changeable later: what for (goal), which CEFR level
    by when (optional), and for a school student the guardian's agreement. The scoring scale (pathway) was fixed
    at registration and is not changed here, so earlier scores stay comparable."""
    user = _token_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if request.method == 'PUT':
        if user.role not in LEARNER_ROLES:
            return jsonify({"error": "Goals are for learner accounts"}), 403
        data = request.get_json() or {}
        if 'goal' in data:
            if data['goal'] not in GOALS:
                return jsonify({"error": "goal must be one of " + ", ".join(GOALS)}), 400
            user.goal = data['goal']
        if 'target_level' in data:
            level = (data.get('target_level') or '').strip().upper() or None
            if level is not None and level not in CEFR_LEVELS:
                return jsonify({"error": "target_level must be a CEFR level (A1-C2)"}), 400
            user.target_level = level
        if 'target_date' in data:
            raw = (data.get('target_date') or '').strip()
            if raw:
                try:
                    when = datetime.date.fromisoformat(raw[:10])
                except ValueError:
                    return jsonify({"error": "target_date must be a date (YYYY-MM-DD)"}), 400
                today = datetime.date.today()
                if not today < when <= today + datetime.timedelta(days=GOAL_MAX_DAYS):
                    return jsonify({"error": "Choose a target date in the next three years"}), 400
                user.target_date = when
            else:
                user.target_date = None
        if data.get('guardian_consent') is True and user.role == 'School Student' and not user.guardian_consent_at:
            user.guardian_consent_at = datetime.datetime.utcnow()
        user.goal_set_at = datetime.datetime.utcnow()
        db.session.commit()
    return jsonify({"user": user.to_dict(), "goals": list(GOALS)}), 200


# --- Purpose-bound shares (contextual integrity) --------------------------------------------------------------
# A learner shares their speaking evidence through grants: each one has a purpose (a CV / LinkedIn link, or one
# application to one employer), a scope (name, workplace track, criteria, full session reports), an end date and
# an access log. /share keeps working: it manages the primary "CV / LinkedIn" grant.

# The learner's own setting for the recruiter portal (privacy card): show_sessions = recruiters may open the full
# session reports. Grants carry their own scope.
SHARE_DEFAULTS = SHARE_SCOPE_DEFAULTS
MAX_ACTIVE_GRANTS = 20
APPLICATION_DAYS = (1, 180, 30)  # minimum, maximum, default days an application grant stays open


def _settings(user):
    return {**SHARE_DEFAULTS, **(user.share_settings or {})}


def _scope(data, current=None):
    current = current or SHARE_SCOPE_DEFAULTS
    data = data if isinstance(data, dict) else {}
    return {k: bool(data.get(k, current.get(k, v))) for k, v in SHARE_SCOPE_DEFAULTS.items()}


def _new_token():
    while True:
        token = secrets.token_urlsafe(18)
        if not ShareGrant.query.filter_by(token=token).first():
            return token


def _primary_grant(user, create=False):
    """The learner's CV / LinkedIn link. A link made before grants existed (users.share_token) becomes one."""
    grant = ShareGrant.query.filter_by(user_id=user.id, is_primary=True, revoked_at=None).first()
    if not grant and user.share_token:
        grant = ShareGrant(user_id=user.id, token=user.share_token, purpose='public', label='CV / LinkedIn',
                           scope=_scope(user.share_settings), is_primary=True)
        db.session.add(grant)
        user.share_token = None
        db.session.commit()
    if not grant and create:
        grant = ShareGrant(user_id=user.id, token=_new_token(), purpose='public', label='CV / LinkedIn',
                           scope=dict(SHARE_SCOPE_DEFAULTS), is_primary=True)
        db.session.add(grant)
        db.session.flush()
    return grant


def _share_view(user):
    grant = _primary_grant(user)
    return {"enabled": bool(grant), "can_share": user.can_share_with_recruiters,
            "path": f"/p/{grant.token}" if grant else None,
            "settings": grant.settings if grant else dict(SHARE_SCOPE_DEFAULTS),
            "grant": grant.to_dict() if grant else None}


@auth_bp.route('/share', methods=['GET', 'PUT'])
def share_profile():
    """The learner's CV / LinkedIn link (the primary public grant). Adults only; turning it off, or making a new
    link, stops the old address working at once."""
    user = _token_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if request.method == 'PUT':
        if not user.can_share_with_recruiters:
            return jsonify({"error": "School student profiles cannot be shared."}), 403
        data = request.get_json() or {}
        grant = _primary_grant(user)
        now = datetime.datetime.utcnow()
        if data.get('enabled') is False:
            if grant:
                grant.revoked_at = now
            grant = None
        elif data.get('enabled') is True:
            if grant and data.get('regenerate'):
                grant.revoked_at = now
                scope = grant.settings
                grant = _primary_grant(user, create=True)
                grant.scope = scope
            elif not grant:
                grant = _primary_grant(user, create=True)
        if grant and isinstance(data.get('settings'), dict):
            grant.scope = _scope(data['settings'], grant.settings)  # a setting left out keeps its value
        db.session.commit()
    return jsonify(_share_view(user)), 200


@auth_bp.route('/shares', methods=['GET', 'POST'])
def shares():
    """All of the learner's grants (GET), or a new one (POST: purpose, audience, label, settings, days)."""
    user = _token_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if not user.can_share_with_recruiters:
        return jsonify({"error": "School student profiles cannot be shared.", "can_share": False}), 403
    _primary_grant(user)  # brings a legacy link over
    if request.method == 'POST':
        data = request.get_json() or {}
        purpose = data.get('purpose') if data.get('purpose') in SHARE_PURPOSES else 'application'
        audience = (data.get('audience') or '').strip()[:120] or None
        if purpose == 'application' and not audience:
            return jsonify({"error": "Name the organization you are applying to."}), 400
        active = [g for g in ShareGrant.query.filter_by(user_id=user.id, revoked_at=None).all()
                  if g.status == 'active']
        if len(active) >= MAX_ACTIVE_GRANTS:
            return jsonify({"error": f"You can have at most {MAX_ACTIVE_GRANTS} active shares. Revoke one first."}), 400
        lo, hi, default = APPLICATION_DAYS
        try:
            days = int(data.get('days') or (default if purpose == 'application' else 0))
        except (TypeError, ValueError):
            days = default
        if purpose == 'application':
            days = min(hi, max(lo, days))
        expires = datetime.datetime.utcnow() + datetime.timedelta(days=days) if days > 0 else None
        # an application usually goes with the full session reports; a public link shows levels only
        base = {**SHARE_SCOPE_DEFAULTS, "show_sessions": purpose == 'application'}
        label = (data.get('label') or '').strip()[:120] or (f"Application: {audience}" if audience else "Shared link")
        grant = ShareGrant(user_id=user.id, token=_new_token(), purpose=purpose, label=label, audience=audience,
                           scope=_scope(data.get('settings'), base), expires_at=expires)
        db.session.add(grant)
        db.session.commit()
        return jsonify({"grant": grant.to_dict()}), 201
    grants = ShareGrant.query.filter_by(user_id=user.id).order_by(ShareGrant.created_at.desc()).limit(100).all()
    return jsonify({"grants": [g.to_dict() for g in grants], "max_active": MAX_ACTIVE_GRANTS,
                    "application_days": {"min": APPLICATION_DAYS[0], "max": APPLICATION_DAYS[1],
                                         "default": APPLICATION_DAYS[2]}}), 200


def _own_grant(grant_id):
    user = _token_user()
    if not user:
        return None, (jsonify({"error": "Unauthorized"}), 401)
    grant = ShareGrant.query.filter_by(id=grant_id, user_id=user.id).first()
    if not grant:
        return None, (jsonify({"error": "Not found"}), 404)
    return grant, None


@auth_bp.route('/shares/<grant_id>', methods=['PUT', 'DELETE'])
def share_grant(grant_id):
    """Change a grant's scope or label (PUT), or revoke it (DELETE): the address stops working at once."""
    grant, err = _own_grant(grant_id)
    if err:
        return err
    if request.method == 'DELETE':
        grant.revoked_at = grant.revoked_at or datetime.datetime.utcnow()
    else:
        if grant.status != 'active':
            return jsonify({"error": "This share has ended."}), 409
        data = request.get_json() or {}
        if isinstance(data.get('settings'), dict):
            grant.scope = _scope(data['settings'], grant.settings)
        if data.get('label'):
            grant.label = str(data['label']).strip()[:120]
    db.session.commit()
    return jsonify({"grant": grant.to_dict()}), 200


@auth_bp.route('/shares/<grant_id>/views', methods=['GET'])
def share_grant_views(grant_id):
    """Who opened this share and what they opened (signed-in recruiters by name and organization)."""
    grant, err = _own_grant(grant_id)
    if err:
        return err
    rows = ShareView.query.filter_by(grant_id=grant.id).order_by(ShareView.viewed_at.desc()).limit(200).all()
    return jsonify({"grant": grant.to_dict(), "views": [v.to_dict() for v in rows]}), 200


def _log_view(grant, what, viewer_id):
    viewer = User.query.get(viewer_id) if viewer_id else None
    org = viewer.organisation if viewer else None
    db.session.add(ShareView(grant_id=grant.id, viewer_id=viewer.id if viewer else None,
                             viewer_name=(viewer.full_name or "A signed-in user") if viewer else None,
                             viewer_org=(org or {}).get("name"), viewer_org_verified=bool((org or {}).get("verified")),
                             what=what[:20]))
    if what == 'profile':
        grant.views = (grant.views or 0) + 1
        grant.last_viewed_at = datetime.datetime.utcnow()


@auth_bp.route('/users/by-share/<token>', methods=['GET'])
@internal_only
def user_by_share(token):
    """For the portal's public pages: the learner behind an active grant, with the grant's scope. ?what= logs the
    view (with ?viewer=<user id> when a signed-in user opened it)."""
    grant = ShareGrant.query.filter_by(token=token).first() if token and len(token) >= 16 else None
    if not grant:
        legacy = User.query.filter_by(share_token=token).first() if token and len(token) >= 16 else None
        grant = _primary_grant(legacy) if legacy else None
    user = User.query.get(grant.user_id) if grant else None
    if not grant or grant.status != 'active' or not user or user.status != 'active' \
            or not user.can_share_with_recruiters:
        return jsonify({"error": "Not found"}), 404
    if request.args.get('what'):
        _log_view(grant, request.args['what'], request.args.get('viewer'))
        db.session.commit()
    return jsonify({**user.to_dict(), "share_settings": grant.settings,
                    "grant": {k: v for k, v in grant.to_dict().items() if k in
                              ("id", "purpose", "label", "audience", "expires_at", "created_at")}}), 200


@auth_bp.route('/users/batch', methods=['POST'])
@internal_only
def users_batch():
    """Several users in one call (portal: applicant lists, invitations), at most 1,000."""
    ids = [i for i in ((request.get_json() or {}).get('ids') or []) if isinstance(i, str)][:1000]
    users = User.query.filter(User.id.in_(ids)).all() if ids else []
    return jsonify({"users": {u.id: u.to_dict() for u in users}}), 200


# --- A recruiter's organisation ---------------------------------------------------------------------------------

@auth_bp.route('/institutions', methods=['GET'])
def list_institutions():
    """Known Sri Lankan schools, universities and institutes, for the teacher sign-up suggestions. Public: names
    and published web domains only."""
    from app.models import institutions
    rows = [{"name": i["name"], "type": i.get("type"), "domain": (i.get("domains") or [None])[0]} for i in institutions()]
    return jsonify({"institutions": rows}), 200


@auth_bp.route('/organisation', methods=['GET', 'PUT'])
def organisation():
    """The recruiter gives their organisation's name, website and business registration number; an
    administrator verifies them. Changing them after verification asks for a new verification."""
    user = _token_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if user.role == 'Teacher':
        if request.method == 'PUT':
            problem = _apply_institution(user, request.get_json() or {})
            if problem:
                return jsonify({"error": problem}), 400
            _audit("submit_institution", user, {"name": user.org_name}, actor=user)
            if not user.org_verified_at:
                notify_admins(user, "sent")
            db.session.commit()
        return jsonify({"organisation": user.organisation}), 200
    if user.role != 'Recruiter':
        return jsonify({"error": "Only recruiters have an organization"}), 403
    if request.method == 'PUT':
        data = request.get_json() or {}
        name = (data.get('name') or '').strip()[:120]
        website = (data.get('website') or '').strip()[:200]
        registration = (data.get('registration') or '').strip()[:60]
        if not name or not website or not registration:
            return jsonify({"error": "Give the organization's name, website and business registration number."}), 400
        if (name, website, registration) != (user.org_name, user.org_website, user.org_registration):
            user.org_name, user.org_website, user.org_registration = name, website, registration
            user.org_submitted_at = datetime.datetime.utcnow()
            user.org_verified_at, user.org_verified_by = None, None
            _audit("submit_organisation", user, {"name": name, "website": website}, actor=user)
            notify_admins(user, "sent")
        db.session.commit()
    return jsonify({"organisation": user.organisation}), 200


# --- Administration (Admin role, or another service with the internal key) ---

def admin_only(f):
    def decorated(*args, **kwargs):
        if not is_internal():
            user = _token_user()
            if not user or user.role != 'Admin' or user.status != 'active':
                return jsonify({"error": "Not found"}), 404
            request.admin = user
        else:
            request.admin = None
        return f(*args, **kwargs)
    decorated.__name__ = f.__name__
    return decorated


def notify_admins(user, what):
    """In-app notice to every administrator that a recruiter's organization or a teacher's institution waits for
    verification (the caller commits)."""
    from app.models import add_notice
    kind = "organization" if user.role == 'Recruiter' else "institution"
    for admin in User.query.filter_by(role='Admin', status='active').all():
        add_notice(admin.id, 'account', f"Verification request: {user.org_name or 'details'}",
                   f"{user.full_name or user.email} ({user.role}) {what} {kind} details for verification.",
                   f"/admin?tab=users&user={user.id}")


def _audit(action, target=None, detail=None, actor=None, target_id=None, target_email=None):
    """Writes one activity-log row. actor defaults to the signed-in administrator (None for another service)."""
    actor = actor if actor is not None else getattr(request, 'admin', None)
    db.session.add(AdminAudit(actor_id=actor.id if actor else None, actor_email=actor.email if actor else None,
                              action=action, target_id=target.id if target else target_id,
                              target_email=target.email if target else target_email, detail=detail or {}))


def _filtered_users():
    q = (request.args.get('q') or '').strip().lower()
    query = User.query
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(User.email.ilike(like), User.full_name.ilike(like)))
    if request.args.get('role'):
        query = query.filter(User.role == request.args['role'])
    if request.args.get('status'):
        query = query.filter(User.status == request.args['status'])
    if request.args.get('verification') == 'waiting':  # organisation / institution details not yet verified
        query = query.filter(User.role.in_(('Recruiter', 'Teacher')), User.org_submitted_at.isnot(None),
                             User.org_verified_at.is_(None))
    return query.order_by(User.created_at.desc())


def _int_arg(name, default, low, high):
    try:
        return min(high, max(low, int(request.args.get(name, default) or default)))
    except (TypeError, ValueError):
        return default


@auth_bp.route('/admin/users', methods=['GET'])
@admin_only
def admin_users():
    query = _filtered_users()
    total = query.count()
    page = _int_arg('page', 1, 1, 100000)
    per_page = _int_arg('per_page', 25, 1, 100)
    users = query.offset((page - 1) * per_page).limit(per_page).all()
    return jsonify({"total": total, "page": page, "per_page": per_page,
                    "users": [u.admin_dict() for u in users]}), 200


@auth_bp.route('/admin/users/export', methods=['GET'])
@admin_only
def admin_users_export():
    """CSV of every user matching the same filters as the list (opens in Excel)."""
    import csv
    import io
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id", "full_name", "email", "role", "status", "pathway", "country", "ui_language",
                     "recruiter_visible", "created_at", "last_login_at"])
    for u in _filtered_users().all():
        d = u.admin_dict()
        writer.writerow([d["id"], d["full_name"] or "", d["email"], d["role"], d["status"], d["pathway"],
                         d["country"] or "", d["ui_language"] or "", d["recruiter_visible"], d["created_at"] or "",
                         d["last_login_at"] or ""])
    _audit("export_users", detail={"filters": {k: v for k, v in request.args.items() if v}})
    db.session.commit()
    return current_app.response_class("﻿" + out.getvalue(), mimetype="text/csv",
                                      headers={"Content-Disposition": "attachment; filename=linguify-users.csv"})


def _temporary_password():
    return secrets.token_urlsafe(12)  # 16 characters


@auth_bp.route('/admin/users', methods=['POST'])
@admin_only
def admin_create_user():
    """An administrator creates a ready-to-use account (any role, including Teacher, Recruiter or Admin).
    Without a password a temporary one is generated and returned once, to be passed on to the person."""
    if not request.admin:
        return jsonify({"error": "Only a signed-in administrator can create accounts"}), 403
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    role = data.get('role')
    if not email or '@' not in email or len(email) > 120:
        return jsonify({"error": "Enter a valid email address"}), 400
    if role not in ROLES_ALL:
        return jsonify({"error": "Unknown role"}), 400
    if email_in_use(email):
        return jsonify({"error": "Email already registered"}), 409
    password = data.get('password') or ''
    generated = not password
    if generated:
        password = _temporary_password()
    minimum = 12 if role == 'Admin' else 8
    if len(password) < minimum:
        return jsonify({"error": f"Use a password of at least {minimum} characters"}), 400
    pathway = data.get('pathway') if data.get('pathway') in ('IELTS', 'CEFR') else determine_pathway(data.get('goal'))
    user = User(email=email, password_hash=generate_password_hash(password), role=role, pathway=pathway,
                is_verified=True, status='active',
                full_name=(data.get('full_name') or '').strip()[:120] or None,
                country=(data.get('country') or '').strip()[:60] or None)
    db.session.add(user)
    db.session.flush()
    _audit("create_user", user, {"role": role, "pathway": pathway})
    db.session.commit()
    return jsonify({"user": user.admin_dict(), "temporary_password": password if generated else None}), 201


@auth_bp.route('/admin/users/<user_id>', methods=['GET'])
@admin_only
def admin_get_user(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "Not found"}), 404
    enrollments = ClassEnrollment.query.filter_by(user_id=user_id).all()
    return jsonify({"user": {**user.admin_dict(),
                             "visibility_updated_at": user.visibility_updated_at.isoformat()
                             if user.visibility_updated_at else None},
                    "enrollments": [e.to_dict() for e in enrollments]}), 200


@auth_bp.route('/admin/users/<user_id>', methods=['PATCH'])
@admin_only
def admin_update_user(user_id):
    """Approve, suspend or reactivate an account, or change its role, pathway, name or country.
    Admins cannot change their own account here."""
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "Not found"}), 404
    if request.admin and request.admin.id == user.id:
        return jsonify({"error": "You cannot change your own account"}), 400
    data = request.get_json() or {}
    changes = {}
    if 'status' in data:
        if data['status'] not in ('active', 'suspended'):
            return jsonify({"error": "status must be active or suspended"}), 400
        if data['status'] != user.status:
            changes['status'] = [user.status, data['status']]
            user.status = data['status']
    if 'role' in data:
        if data['role'] not in ROLES_ALL:
            return jsonify({"error": "Unknown role"}), 400
        if data['role'] != user.role:
            changes['role'] = [user.role, data['role']]
            user.role = data['role']
            if not user.can_share_with_recruiters:
                user.recruiter_visible = False  # minors and staff are never listed for recruiters
    if 'pathway' in data:
        if data['pathway'] not in ('IELTS', 'CEFR'):
            return jsonify({"error": "pathway must be IELTS or CEFR"}), 400
        if data['pathway'] != user.pathway:
            changes['pathway'] = [user.pathway, data['pathway']]
            user.pathway = data['pathway']
    if 'teaching_pathways' in data and user.role == 'Teacher':
        tp = str(data.get('teaching_pathways') or '').upper()
        if tp not in TEACHING_PATHWAYS:
            return jsonify({"error": "teaching_pathways must be CEFR, IELTS or BOTH"}), 400
        if tp != (user.teaching_pathways or 'BOTH'):
            changes['teaching_pathways'] = [user.teaching_pathways or 'BOTH', tp]
            user.teaching_pathways = tp
    for field, size in (('full_name', 120), ('country', 60)):
        if field in data:
            value = (data.get(field) or '').strip()[:size] or None
            if value != getattr(user, field):
                changes[field] = [getattr(user, field), value]
                setattr(user, field, value)
    if 'teacher_checks' in data and user.role == 'Teacher':
        from app.models import TEACHER_CHECKS
        checks = {k: bool(v) for k, v in (data.get('teacher_checks') or {}).items() if k in TEACHER_CHECKS}
        note = str((data.get('teacher_checks') or {}).get('note') or '').strip()[:300]
        details = dict(user.staff_details or {})
        new_checks = {**checks, "note": note or None,
                      "by": request.admin.email if request.admin else "service",
                      "at": datetime.datetime.utcnow().isoformat() + "Z"}
        if new_checks != details.get("checks"):
            changes['teacher_checks'] = [details.get("checks"), new_checks]
            details["checks"] = new_checks
            user.staff_details = details
    if 'org_verified' in data:
        if user.role not in ('Recruiter', 'Teacher'):
            return jsonify({"error": "Only a recruiter's organization or a teacher's institution can be verified"}), 400
        if user.role == 'Teacher' and data['org_verified']:
            done = [k for k, v in ((user.staff_details or {}).get("checks") or {}).items()
                    if v is True and k != 'note']
            if not user.org_name:
                return jsonify({"error": "The teacher has not given their institution yet"}), 400
            if not done:
                return jsonify({"error": "Record at least one check you made (staff page, call to the institution, "
                                         "staff ID or institution e-mail) before verifying."}), 400
        elif data['org_verified'] and not (user.org_name and user.org_website and user.org_registration):
            return jsonify({"error": "The recruiter has not given the organization's details yet"}), 400
        verified = bool(data['org_verified'])
        if verified != (user.org_verified_at is not None):
            changes['org_verified'] = [not verified, verified]
            user.org_verified_at = datetime.datetime.utcnow() if verified else None
            user.org_verified_by = request.admin.id if (verified and request.admin) else None
    if not changes:
        return jsonify({"user": user.admin_dict()}), 200
    status_change = changes.get('status')
    action = ("approve_user" if status_change and status_change[0] == 'pending' else
              "suspend_user" if status_change and status_change[1] == 'suspended' else
              "reactivate_user" if status_change else
              "change_role" if 'role' in changes else
              ("verify_organisation" if changes['org_verified'][1] else "unverify_organisation")
              if 'org_verified' in changes else
              "teacher_checks" if 'teacher_checks' in changes else "edit_user")
    _audit(action, user, {"changes": changes})
    from app.models import add_notice
    home = '/portal' if user.role in STAFF_ROLES else '/admin' if user.role == 'Admin' else '/dashboard'
    if action == 'approve_user' and changes.get('org_verified') == [False, True]:
        add_notice(user.id, 'account', 'Your account is active and verified',
                   f'An administrator approved your account and verified {user.org_name}. You can now use every '
                   'part of Linguify.', home)
    elif action in ('approve_user', 'reactivate_user'):
        add_notice(user.id, 'account', 'Your account is active',
                   'An administrator approved your account. You can now use every part of Linguify.', home)
    elif action == 'verify_organisation' and user.role == 'Teacher':
        add_notice(user.id, 'account', 'Your institution is verified',
                   'Learners in your classes now see the verified teacher badge.', '/portal')
    elif action == 'verify_organisation':
        add_notice(user.id, 'account', 'Your organization is verified',
                   'Learners now see the verified badge, and you can send them requests.', '/portal')
    elif action == 'unverify_organisation':
        add_notice(user.id, 'account', 'Your organization needs to be verified again',
                   'Check your organization details under Settings.', '/settings/organisation')
    elif action == 'change_role':
        add_notice(user.id, 'account', 'Your account type was changed',
                   f'An administrator changed your account to {user.role}. Sign in again to see your new pages.', home)
    db.session.commit()
    return jsonify({"user": user.admin_dict()}), 200


@auth_bp.route('/admin/users/<user_id>/reset-password', methods=['POST'])
@admin_only
def admin_reset_password(user_id):
    """Sets a new temporary password and returns it once; the administrator passes it on to the person."""
    if not request.admin:
        return jsonify({"error": "Only a signed-in administrator can reset passwords"}), 403
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "Not found"}), 404
    if request.admin.id == user.id:
        return jsonify({"error": "Use tools/admin/create_admin.py to change your own password"}), 400
    password = _temporary_password()
    user.password_hash = generate_password_hash(password)
    _audit("reset_password", user)
    db.session.commit()
    return jsonify({"temporary_password": password}), 200


@auth_bp.route('/admin/users/<user_id>', methods=['DELETE'])
@internal_only  # only through the portal's erasure process, which also removes the user's other data
def admin_delete_user(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({"status": "not found"}), 200
    ClassEnrollment.query.filter_by(user_id=user_id).delete()
    LoginEvent.query.filter_by(user_id=user_id).delete()
    from app.models import Feedback, Notification
    Notification.query.filter_by(user_id=user_id).delete()
    # ratings stay in the totals, but no longer say whose they were (PDPA)
    Feedback.query.filter_by(user_id=user_id).update({"user_id": None})
    grant_ids = [g.id for g in ShareGrant.query.filter_by(user_id=user_id).all()]
    if grant_ids:
        ShareView.query.filter(ShareView.grant_id.in_(grant_ids)).delete(synchronize_session=False)
    ShareGrant.query.filter_by(user_id=user_id).delete()
    ShareView.query.filter_by(viewer_id=user_id).update({"viewer_id": None, "viewer_name": None})
    # the activity log keeps that an erasure happened, but no longer who the person was (PDPA)
    AdminAudit.query.filter_by(target_id=user_id).update({"target_email": None})
    email = user.email
    db.session.delete(user)
    db.session.commit()
    return jsonify({"status": "deleted", "email": email}), 200


@auth_bp.route('/admin/users/lookup', methods=['POST'])
@admin_only
def admin_lookup_users():
    """{id: {email, full_name, role, status}} for a list of user ids (admin console tables)."""
    ids = [i for i in ((request.get_json() or {}).get('ids') or []) if isinstance(i, str)][:1000]
    users = User.query.filter(User.id.in_(ids)).all() if ids else []
    return jsonify({"users": {u.id: {"email": u.email, "full_name": u.full_name, "role": u.role,
                                     "status": u.status} for u in users}}), 200


@auth_bp.route('/admin/enrollment-counts', methods=['GET'])
@admin_only
def admin_enrollment_counts():
    rows = db.session.query(ClassEnrollment.class_code, db.func.count()).group_by(ClassEnrollment.class_code).all()
    return jsonify({"counts": {code: n for code, n in rows}}), 200


@auth_bp.route('/admin/audit', methods=['GET'])
@admin_only
def admin_audit_list():
    query = AdminAudit.query
    if request.args.get('action'):
        query = query.filter(AdminAudit.action == request.args['action'])
    if request.args.get('target_id'):
        query = query.filter(AdminAudit.target_id == request.args['target_id'])
    q = (request.args.get('q') or '').strip().lower()
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(AdminAudit.actor_email.ilike(like), AdminAudit.target_email.ilike(like)))
    total = query.count()
    page = _int_arg('page', 1, 1, 100000)
    per_page = _int_arg('per_page', 30, 1, 100)
    rows = query.order_by(AdminAudit.created_at.desc(), AdminAudit.id.desc()) \
        .offset((page - 1) * per_page).limit(per_page).all()
    return jsonify({"total": total, "page": page, "per_page": per_page, "entries": [r.to_dict() for r in rows]}), 200


@auth_bp.route('/admin/audit', methods=['POST'])
@internal_only
def admin_audit_record():
    """Other services (the portal) record administrator actions here, so there is one activity log."""
    data = request.get_json() or {}
    if not data.get('action'):
        return jsonify({"error": "action is required"}), 400
    request.admin = None
    actor = User.query.get(data['actor_id']) if data.get('actor_id') else None
    target = User.query.get(data['target_id']) if data.get('target_id') else None
    _audit(str(data['action'])[:40], target, data.get('detail'), actor=actor,
           target_id=data.get('target_id'), target_email=data.get('target_email'))
    db.session.commit()
    return jsonify({"status": "recorded"}), 201


@auth_bp.route('/admin/stats', methods=['GET'])
@admin_only
def admin_stats():
    by_role = dict(db.session.query(User.role, db.func.count()).group_by(User.role).all())
    by_status = dict(db.session.query(User.status, db.func.count()).group_by(User.status).all())
    by_country = db.session.query(User.country, db.func.count()).group_by(User.country) \
        .order_by(db.func.count().desc()).limit(10).all()
    by_language = dict(db.session.query(User.ui_language, db.func.count()).group_by(User.ui_language).all())
    since = datetime.datetime.utcnow() - datetime.timedelta(days=30)
    signups = db.session.query(db.func.date(User.created_at), db.func.count()) \
        .filter(User.created_at >= since).group_by(db.func.date(User.created_at)).all()
    return jsonify({
        "total_users": sum(by_role.values()),
        "by_role": by_role,
        "by_status": by_status,
        "by_country": [{"country": c or "Not given", "users": n} for c, n in by_country],
        "by_language": {(k or "not set"): v for k, v in by_language.items()},
        "signups_30d": [{"date": str(d), "users": n} for d, n in signups],
        "active_7d": User.query.filter(User.last_login_at >= datetime.datetime.utcnow()
                                       - datetime.timedelta(days=7)).count(),
        "verification_waiting": User.query.filter(User.role.in_(('Recruiter', 'Teacher')),
                                                  User.org_submitted_at.isnot(None),
                                                  User.org_verified_at.is_(None)).count(),
        "org_verified": User.query.filter(User.role.in_(('Recruiter', 'Teacher')),
                                          User.org_verified_at.isnot(None)).count(),
    }), 200


@auth_bp.route('/users/candidates', methods=['GET'])
@internal_only  # Fix (D02): the learner list is for the portal service only
def get_candidates():
    # Only adult learners who opted in are visible to recruiters (S9: consent and minors)
    users = User.query.filter(User.role.in_(['University Student', 'Working Professional']),
                              User.recruiter_visible.is_(True), User.status == 'active').all()
    
    return jsonify({
        "status": "success",
        "total": len(users),
        "users": [u.to_dict() for u in users]
    }), 200

# Required by Portal Svc (5005) to fetch user details
@auth_bp.route('/user/<user_id>', methods=['GET'])
@internal_only  # Fix (D02)
def get_user(user_id):
    user = User.query.get(user_id)
    return jsonify(user.to_dict()) if user else (jsonify({"error": "Not found"}), 404)

# Used by the portal's billing module: an institution licence covers the learners of a teacher's classes
@auth_bp.route('/user/<user_id>/classes', methods=['GET'])
@internal_only
def get_user_classes(user_id):
    rows = ClassEnrollment.query.filter_by(user_id=user_id).order_by(ClassEnrollment.joined_at).all()
    return jsonify({"user_id": user_id, "class_codes": [e.class_code for e in rows],
                    "enrollments": [e.to_dict() for e in rows]}), 200

@auth_bp.route('/internal/find-teacher', methods=['GET'])
@internal_only
def find_teacher():
    """Join requests: the one active teacher whose e-mail or @username is exactly q (no partial search, so learners
    cannot browse the list of teachers). Returns only what a learner needs to recognise the teacher."""
    q = str(request.args.get('q') or '').strip().lower()
    if not q:
        return jsonify({"teacher": None}), 200
    if q.startswith('@'):
        user = User.query.filter(db.func.lower(User.username) == q[1:]).first()
    elif '@' in q:
        user = User.query.filter(db.func.lower(User.email) == q).first()
    else:
        user = User.query.filter(db.func.lower(User.username) == q).first()
    if not user or user.role != 'Teacher' or user.status != 'active':
        return jsonify({"teacher": None}), 200
    return jsonify({"teacher": user.to_dict()}), 200


@auth_bp.route('/internal/enroll', methods=['POST'])
@internal_only
def internal_enroll():
    """Join requests: the teacher approved, so the portal enrols the learner (only learner accounts)."""
    data = request.get_json() or {}
    user = User.query.get(str(data.get('user_id') or ''))
    code = str(data.get('class_code') or '').strip().upper()
    if not user or user.role not in LEARNER_ROLES or not code:
        return jsonify({"error": "Not a learner account"}), 400
    existing = ClassEnrollment.query.filter_by(user_id=user.id, class_code=code).first()
    if existing:
        return jsonify({"message": "Already enrolled", "enrollment": existing.to_dict()}), 200
    enrollment = ClassEnrollment(user_id=user.id, class_code=code)
    db.session.add(enrollment)
    db.session.commit()
    return jsonify({"message": "Enrolled", "enrollment": enrollment.to_dict()}), 201


@auth_bp.route('/class-members/<class_code>', methods=['GET'])
@internal_only  # Fix (D02)
def get_class_members(class_code):
    clean_code = class_code.strip().upper()
    
    # 1. Query all enrollments for this class code
    enrollments = ClassEnrollment.query.filter_by(class_code=clean_code).all()
    user_ids = [e.user_id for e in enrollments]

    if not user_ids:
        return jsonify({"class_code": clean_code, "students": []}), 200

    # 2. Query the User objects for those enrolled IDs
    users = User.query.filter(User.id.in_(user_ids)).all()

    # 3. Return the formatted student list
    return jsonify({
        "class_code": clean_code,
        "students": [u.to_dict() for u in users]
    }), 200

# from flask import Blueprint, request, jsonify
# from werkzeug.security import generate_password_hash, check_password_hash
# from app.models import db, User
# from app.services.pathway_logic import determine_pathway
# import jwt, datetime, os

# auth_bp = Blueprint('auth', __name__)

# @auth_bp.route('/register', methods=['POST'])
# def register():
#     data = request.get_json()
#     if User.query.filter_by(email=data['email']).first():
#         return jsonify({"error": "Exists"}), 409
    
#     pathway = determine_pathway(data.get('goal'))
#     user = User(email=data['email'], password_hash=generate_password_hash(data['password']),
#                 role=data['role'], pathway=pathway)
#     db.session.add(user)
#     db.session.commit()
#     return jsonify({"user": user.to_dict()}), 201

# @auth_bp.route('/login', methods=['POST'])
# def login():
#     data = request.get_json()
#     user = User.query.filter_by(email=data.get('email')).first()
#     if user and check_password_hash(user.password_hash, data.get('password')):
#         token = jwt.encode({
#             'user_id': user.id, 'role': user.role, 'pathway': user.pathway,
#             'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
#         }, os.getenv('JWT_SECRET_KEY'), algorithm='HS256')
#         return jsonify({"token": token, "user": user.to_dict()})
#     return jsonify({"error": "Invalid"}), 401

# # NEW: Required by Portal Svc (5005) to fetch user details
# @auth_bp.route('/user/<user_id>', methods=['GET'])
# def get_user(user_id):
#     user = User.query.get(user_id)
#     return jsonify(user.to_dict()) if user else (jsonify({"error": "Not found"}), 404)