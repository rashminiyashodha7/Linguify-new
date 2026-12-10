"""Account settings for every role (learner, teacher, recruiter, administrator).

Profile    GET/PUT /api/auth/profile                 name, @username, headline, bio, institution, country, language
           GET     /api/auth/username-available?u=
           PUT/DELETE /api/auth/profile/avatar        profile photo (re-encoded 256 x 256 WebP, metadata removed)
           GET     /api/auth/avatar/<user_id>         the photo (no sign-in, so <img> can load it; versioned URL)
Security   PUT     /api/auth/account/password         current + new password; ends every other session
Recovery   POST    /api/auth/password/forgot          e-mail: a six-digit code if an account exists (same answer either way)
           POST    /api/auth/password/verify          e-mail + code: a single-use reset ticket (15 minutes)
           POST    /api/auth/password/reset           ticket + new password: saved, every session ends, owner told
           POST    /api/auth/account/email            new address + password: a code is sent to the new address
           POST    /api/auth/account/email/confirm    the code: the address changes, the old one is told
           GET     /api/auth/account/security         sign-in history, last password change
           POST    /api/auth/account/signout-others   ends every other session (this one gets a new token)
Notices    GET/PUT /api/auth/account/notifications    e-mail preferences (security notices are always sent)
Services   POST    /api/auth/internal/verify-password  (portal: self-service account deletion)
           GET     /api/auth/internal/token-version/<id>

Standards followed: NIST SP 800-63B (at least 8 characters, up to 128, no composition rules, refuse common and
context-specific passwords, no forced periodic change), OWASP ASVS (current password to change it, notify the
user of changes to credentials, option to end other sessions, sign-in throttling), Sri Lanka PDPA and GDPR (the
user sees and controls their data; export and deletion are in the portal's account routes).
"""
import datetime
import hashlib
import io
import os
import re
import secrets
import threading

import jwt
from flask import Blueprint, Response, current_app, jsonify, request
from flask_mail import Message
from werkzeug.security import check_password_hash, generate_password_hash

from app.models import AdminAudit, LoginEvent, NOTIFY_DEFAULTS, User, add_notice, db, email_in_use
from app.utils.auth_check import forget_version, internal_only

account_bp = Blueprint('account', __name__)
LANGUAGES = ('en', 'si', 'ta')
USERNAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9._]{1,28})[a-z0-9]$")
RESERVED = {"admin", "administrator", "root", "support", "help", "linguify", "system", "staff", "moderator",
            "security", "api", "null", "undefined", "me", "settings", "login", "register", "verify"}
PASSWORD_MIN, PASSWORD_MAX = 8, 128
AVATAR_MAX_BYTES = 3 * 1024 * 1024
AVATAR_SIZE = 256
CODE_MINUTES = 10
# the most common passwords (refused, NIST SP 800-63B 5.1.1.2); with the e-mail, name and username of the user
COMMON = {"password", "password1", "password123", "123456", "1234567", "12345678", "123456789", "1234567890",
          "qwerty", "qwerty123", "qwertyuiop", "abc123", "111111", "000000", "iloveyou", "admin", "admin123",
          "welcome", "welcome1", "letmein", "monkey", "dragon", "football", "baseball", "sunshine", "princess",
          "passw0rd", "p@ssw0rd", "p@ssword", "123123", "654321", "superman", "trustno1", "linguify",
          "linguify123", "english", "english123", "srilanka", "srilanka123", "colombo", "colombo123",
          "asdfghjkl", "zxcvbnm", "1q2w3e4r", "1qaz2wsx", "qazwsx", "changeme", "secret", "master", "hello123"}


# --- helpers ----------------------------------------------------------------------------------------------------

def _me():
    from app.routes.auth_routes import _token_user
    return _token_user()


def _new_token(user):
    from app.routes.auth_routes import _token_for
    return _token_for(user)


def _bump(user):
    """Ends every session of this user (all services see the new version within a minute)."""
    user.token_version = (user.token_version or 0) + 1
    forget_version(user.id)


def password_problem(password, user=None, email=None):
    """None when the password is acceptable, else the reason (NIST SP 800-63B)."""
    p = password or ""
    if len(p) < PASSWORD_MIN:
        return f"Use at least {PASSWORD_MIN} characters."
    if len(p) > PASSWORD_MAX:
        return f"Use at most {PASSWORD_MAX} characters."
    low = p.lower()
    if low in COMMON or len(set(low)) <= 2:
        return "This password is too common or easy to guess. Choose another one."
    context = {(email or (user.email if user else "")).split("@")[0].lower(),
               (user.username or "").lower() if user else "", ((user.full_name or "") if user else "").lower().replace(" ", "")}
    if any(c and len(c) >= 4 and c in low for c in context):
        return "Do not use your name, username or e-mail address in your password."
    return None


def send_mail(to, subject, lines, button=None, code=None, reason=None):
    """A short e-mail in Linguify's layout, sent from the system mailbox (app/services/mailer.py). Without mail
    settings it is printed instead (development)."""
    from app.services import mailer
    return mailer.send(to, subject, lines, button, code=code, reason=reason)


def _web(path):
    return os.getenv("PUBLIC_WEB_URL", "http://127.0.0.1:8080").rstrip("/") + path


def _audit(user, action, detail=None):
    db.session.add(AdminAudit(actor_id=user.id, actor_email=user.email, action=action, target_id=user.id,
                              target_email=user.email, detail=detail or {}))


def _client():
    ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()
    if ":" in ip:  # IPv6: keep the first four groups
        ip = ":".join(ip.split(":")[:4]) + ":…"
    elif ip.count(".") == 3:
        ip = ".".join(ip.split(".")[:3]) + ".x"
    ua = request.headers.get("User-Agent", "")
    browser = next((b for b, k in (("Edge", "Edg/"), ("Chrome", "Chrome/"), ("Firefox", "Firefox/"),
                                   ("Safari", "Safari/")) if k in ua), "Browser")
    system = next((s for s, k in (("Windows", "Windows"), ("Android", "Android"), ("iPhone", "iPhone"),
                                  ("iPad", "iPad"), ("macOS", "Mac OS"), ("Linux", "Linux")) if k in ua), "")
    if "python-requests" in ua:
        browser, system = "Script", ""
    return ip, (f"{browser} on {system}" if system else browser)


def record_login(user, success, method):
    ip, agent = _client()
    db.session.add(LoginEvent(user_id=user.id, ip=ip, agent=agent, success=success, method=method))


# --- profile ----------------------------------------------------------------------------------------------------

def username_problem(name, user=None):
    if not USERNAME_RE.match(name or ""):
        return "3 to 30 characters: lower-case letters, numbers, dots and underscores; start and end with a letter or number."
    if name in RESERVED:
        return "This username is reserved."
    other = User.query.filter(db.func.lower(User.username) == name).first()
    if other and (not user or other.id != user.id):
        return "This username is taken."
    return None


def linkedin_problem(value):
    """A LinkedIn profile address: https://www.linkedin.com/in/<name> (country sub-domains such as lk.linkedin.com
    too). Returns (clean url or None, error or None)."""
    from urllib.parse import urlparse
    raw = str(value or '').strip()
    if not raw:
        return None, None
    if not raw.lower().startswith(('http://', 'https://')):
        raw = 'https://' + raw
    u = urlparse(raw)
    host = (u.hostname or '').lower()
    parts = [p for p in u.path.split('/') if p]
    if not (host == 'linkedin.com' or host.endswith('.linkedin.com')) or len(parts) < 2 or parts[0] != 'in':
        return None, "Enter your LinkedIn profile address, for example https://www.linkedin.com/in/your-name"
    return f"https://www.linkedin.com/in/{parts[1]}"[:200], None


@account_bp.route('/profile', methods=['GET', 'PUT'])
def profile():
    """The signed-in user's own profile."""
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if request.method == 'PUT':
        data = request.get_json() or {}
        if 'username' in data:
            name = (data.get('username') or '').strip().lower().lstrip('@') or None
            if name:
                problem = username_problem(name, user)
                if problem:
                    return jsonify({"error": problem, "field": "username"}), 400
            user.username = name
        for field, size in (('full_name', 120), ('country', 60), ('job_field', 80), ('headline', 120),
                            ('bio', 500), ('career_role', 60)):
            if field in data:
                setattr(user, field, (data.get(field) or '').strip()[:size] or None)
        if 'career_tier' in data:
            user.career_tier = data['career_tier'] if data['career_tier'] in ('trainee', 'associate', 'senior', 'lead') else None
        if 'linkedin_url' in data:
            url, problem = linkedin_problem(data.get('linkedin_url'))
            if problem:
                return jsonify({"error": problem, "field": "linkedin_url"}), 400
            user.linkedin_url = url
        if 'teaching_pathways' in data and user.role == 'Teacher':
            tp = str(data.get('teaching_pathways') or '').upper()
            if tp not in ('CEFR', 'IELTS', 'BOTH'):
                return jsonify({"error": "Choose CEFR, IELTS or both.", "field": "teaching_pathways"}), 400
            user.teaching_pathways = tp
        if 'institution' in data and user.role in ('Teacher', 'Recruiter', 'University Student', 'School Student'):
            user.institution = (data.get('institution') or '').strip()[:120] or None
        if data.get('ui_language') in LANGUAGES:
            user.ui_language = data['ui_language']
        if 'full_name' in data and not user.full_name:
            return jsonify({"error": "Your name cannot be empty.", "field": "full_name"}), 400
        db.session.commit()
    return jsonify({"user": user.to_dict()}), 200


@account_bp.route('/username-available', methods=['GET'])
def username_available():
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    name = (request.args.get('u') or '').strip().lower().lstrip('@')
    problem = username_problem(name, user)
    return jsonify({"username": name, "available": problem is None, "reason": problem}), 200


@account_bp.route('/profile/avatar', methods=['PUT', 'DELETE'])
def avatar_upload():
    """A profile photo: JPEG, PNG or WebP up to 3 MB. It is decoded, cropped to a centred square, resized to
    256 x 256 and saved as WebP, which drops any metadata (camera, GPS location)."""
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if request.method == 'DELETE':
        user.avatar, user.avatar_version = None, None
        db.session.commit()
        return jsonify({"user": user.to_dict()}), 200
    f = request.files.get('avatar')
    raw = f.read(AVATAR_MAX_BYTES + 1) if f else b""
    if not raw:
        return jsonify({"error": "Choose an image."}), 400
    if len(raw) > AVATAR_MAX_BYTES:
        return jsonify({"error": "The image is larger than 3 MB."}), 400
    try:
        from PIL import Image, ImageOps
        Image.MAX_IMAGE_PIXELS = 40_000_000  # refuses decompression bombs
        img = Image.open(io.BytesIO(raw))
        if img.format not in ("JPEG", "PNG", "WEBP"):
            return jsonify({"error": "Use a JPEG, PNG or WebP image."}), 400
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB")
        img = ImageOps.fit(img, (AVATAR_SIZE, AVATAR_SIZE), method=Image.LANCZOS)
        out = io.BytesIO()
        img.save(out, "WEBP", quality=85, method=6)
    except Exception:  # noqa: BLE001  not an image
        return jsonify({"error": "This file is not an image we can read."}), 400
    data = out.getvalue()
    user.avatar = data
    user.avatar_version = hashlib.sha256(data).hexdigest()[:12]
    db.session.commit()
    return jsonify({"user": user.to_dict()}), 200


@account_bp.route('/avatar/<user_id>', methods=['GET'])
def avatar_image(user_id):
    """The photo itself. The address contains the version, so it can be cached for a year."""
    user = User.query.options(db.undefer(User.avatar)).get(user_id)
    if not user or not user.avatar or user.status == 'deleted':
        return jsonify({"error": "Not found"}), 404
    return Response(user.avatar, mimetype="image/webp",
                    headers={"Cache-Control": "public, max-age=31536000, immutable",
                             "X-Content-Type-Options": "nosniff"})


# --- security ---------------------------------------------------------------------------------------------------

@account_bp.route('/account/password', methods=['PUT'])
def change_password():
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json() or {}
    if not check_password_hash(user.password_hash, data.get('current_password') or ''):
        return jsonify({"error": "Your current password is not correct.", "field": "current_password"}), 400
    new = data.get('new_password') or ''
    problem = password_problem(new, user)
    if problem:
        return jsonify({"error": problem, "field": "new_password"}), 400
    if check_password_hash(user.password_hash, new):
        return jsonify({"error": "Choose a password different from the current one.", "field": "new_password"}), 400
    user.password_hash = generate_password_hash(new)
    user.password_changed_at = datetime.datetime.utcnow()
    _bump(user)  # every other session ends; this device gets a new token below
    _audit(user, "change_password")
    add_notice(user.id, 'security', 'Your password was changed',
               'Every other sign-in was ended. If this was not you, reset your password at once.', '/settings/security')
    db.session.commit()
    send_mail(user.email, "Your Linguify password was changed",
              ["The password of your Linguify account was just changed, and every other sign-in was ended.",
               "If this was not you, reset your password at once and contact support."],
              ("Sign in", _web("/login")))
    return jsonify({"token": _new_token(user), "user": user.to_dict()}), 200


@account_bp.route('/account/email', methods=['POST'])
def request_email_change():
    """Step 1: the new address and the current password; a six-digit code goes to the new address."""
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json() or {}
    new = (data.get('new_email') or '').strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", new) or len(new) > 120:
        return jsonify({"error": "Enter a valid e-mail address.", "field": "new_email"}), 400
    if new == user.email:
        return jsonify({"error": "This is already your e-mail address.", "field": "new_email"}), 400
    if not check_password_hash(user.password_hash, data.get('password') or ''):
        return jsonify({"error": "Your password is not correct.", "field": "password"}), 400
    if email_in_use(new, exclude_id=user.id):
        return jsonify({"error": "Another account uses this address.", "field": "new_email"}), 409
    key = f"email-change:{user.id}"
    previous = current_app.otp_store.get(key)
    now = datetime.datetime.utcnow()
    if previous and (now - previous['sent']).total_seconds() < 60:
        return jsonify({"error": "Please wait a minute before asking for another code."}), 429
    code = f"{secrets.randbelow(10 ** 6):06d}"
    current_app.otp_store[key] = {"otp": code, "email": new, "sent": now, "attempts": 0,
                                  "expires": now + datetime.timedelta(minutes=CODE_MINUTES)}
    sent = send_mail(new, "Confirm your new Linguify e-mail address",
                     [f"Enter this code in Linguify to confirm your new e-mail address. It works for {CODE_MINUTES} minutes.",
                      "If you did not ask to change your e-mail address, ignore this message."], code=code)
    out = {"sent_to": new, "expires_minutes": CODE_MINUTES}
    if not sent and os.getenv("FLASK_ENV") != "production" and not current_app.config.get('MAIL_PASSWORD'):
        out["dev_code"] = code  # development without mail settings only
    return jsonify(out), 200


@account_bp.route('/account/email/confirm', methods=['POST'])
def confirm_email_change():
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    key = f"email-change:{user.id}"
    item = current_app.otp_store.get(key)
    if not item or item['expires'] < datetime.datetime.utcnow():
        current_app.otp_store.pop(key, None)
        return jsonify({"error": "The code has expired. Ask for a new one."}), 400
    if not secrets.compare_digest(item['otp'], str((request.get_json() or {}).get('code') or '').strip()):
        item['attempts'] += 1
        if item['attempts'] >= 5:
            current_app.otp_store.pop(key, None)
            return jsonify({"error": "Too many wrong codes. Ask for a new one."}), 400
        return jsonify({"error": "The code is not correct.", "field": "code"}), 400
    if email_in_use(item['email'], exclude_id=user.id):
        current_app.otp_store.pop(key, None)
        return jsonify({"error": "Another account now uses this address."}), 409
    old = user.email
    user.email = item['email']
    _bump(user)
    _audit(user, "change_email", {"from": old[:2] + "…", "to": item['email'][:2] + "…"})
    add_notice(user.id, 'security', 'Your e-mail address was changed',
               f"Linguify now writes to {item['email']}.", '/settings/security')
    db.session.commit()
    current_app.otp_store.pop(key, None)
    send_mail(old, "Your Linguify e-mail address was changed",
              [f"The e-mail address of your Linguify account was changed to {item['email']}.",
               "If this was not you, contact support at once."])
    return jsonify({"token": _new_token(user), "user": user.to_dict()}), 200


@account_bp.route('/account/security', methods=['GET'])
def security_overview():
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    events = LoginEvent.query.filter_by(user_id=user.id).order_by(LoginEvent.at.desc()).limit(15).all()
    return jsonify({"last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
                    "password_changed_at": user.password_changed_at.isoformat() if user.password_changed_at else None,
                    "created_at": user.created_at.isoformat() if user.created_at else None,
                    "sign_ins": [e.to_dict() for e in events],
                    "failed_30d": LoginEvent.query.filter(
                        LoginEvent.user_id == user.id, LoginEvent.success.is_(False),
                        LoginEvent.at >= datetime.datetime.utcnow() - datetime.timedelta(days=30)).count(),
                    "password_policy": {"min": PASSWORD_MIN, "max": PASSWORD_MAX}}), 200


@account_bp.route('/account/signout-others', methods=['POST'])
def signout_others():
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    _bump(user)
    _audit(user, "signout_everywhere")
    db.session.commit()
    return jsonify({"token": _new_token(user), "user": user.to_dict()}), 200


@account_bp.route('/account/notifications', methods=['GET', 'PUT'])
def notifications():
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if request.method == 'PUT':
        data = request.get_json() or {}
        user.notify_prefs = {k: bool(data.get(k, v)) for k, v in user.notifications.items() if k in NOTIFY_DEFAULTS}
        db.session.commit()
    return jsonify({"notify": user.notifications}), 200


# --- for the other services --------------------------------------------------------------------------------------

@account_bp.route('/internal/verify-password', methods=['POST'])
@internal_only
def verify_password():
    data = request.get_json() or {}
    user = User.query.get(data.get('user_id') or '')
    ok = bool(user and check_password_hash(user.password_hash, data.get('password') or ''))
    return jsonify({"ok": ok}), 200


@account_bp.route('/internal/token-version/<user_id>', methods=['GET'])
@internal_only
def token_version(user_id):
    user = User.query.get(user_id)
    if not user or user.status != 'active':
        return jsonify({"error": "Not found"}), 404
    return jsonify({"tv": user.token_version or 0}), 200


@account_bp.route('/internal/notify', methods=['POST'])
@internal_only
def notify():
    """Another service asks for an e-mail to a user; it is sent only if the user wants this kind (prefs)."""
    data = request.get_json() or {}
    user = User.query.get(data.get('user_id') or '')
    kind = data.get('kind')
    if not user or user.status != 'active':
        return jsonify({"sent": False, "reason": "no user"}), 200
    # the in-app notice (the bell) is always added; the e-mail follows the user's e-mail preferences
    path = data.get('path') if str(data.get('path') or '').startswith('/') else None
    add_notice(user.id, kind if kind in NOTIFY_DEFAULTS else 'account', str(data.get('subject') or 'Linguify'),
               " ".join(str(x) for x in (data.get('lines') or [])[:2])[:500] or None, path)
    db.session.commit()
    if data.get('in_app_only'):
        return jsonify({"sent": False, "reason": "in-app only"}), 200
    if kind not in NOTIFY_DEFAULTS or not user.notifications.get(kind):
        return jsonify({"sent": False, "reason": "switched off"}), 200
    lines = [str(x)[:500] for x in (data.get('lines') or [])][:6]
    path = data.get('path') if str(data.get('path') or '').startswith('/') else None
    sent = send_mail(user.email, str(data.get('subject') or 'Linguify')[:150], lines,
                     (str(data.get('button') or 'Open Linguify')[:40], _web(path)) if path else None)
    return jsonify({"sent": sent}), 200


@account_bp.route('/internal/mail', methods=['POST'])
@internal_only
def internal_mail():
    """Another service sends an e-mail to an address that may not have an account (for example the
    administrator's answer to a message from the public Contact page), from the system mailbox."""
    data = request.get_json() or {}
    to = str(data.get('to') or '').strip()
    if not re.match(r"^[^@\s]{1,64}@[^@\s]+\.[A-Za-z]{2,}$", to):
        return jsonify({"sent": False, "error": "invalid address"}), 400
    lines = [str(x)[:2000] for x in (data.get('lines') or [])][:12]
    sent = send_mail(to, str(data.get('subject') or 'Linguify')[:150], lines,
                     reason=str(data.get('reason') or '')[:200] or None)
    return jsonify({"sent": bool(sent)}), 200


@account_bp.route('/internal/export/<user_id>', methods=['GET'])
@internal_only
def export_user(user_id):
    """Everything the identity service holds about one user (portal: "Download my data")."""
    from app.models import ClassEnrollment, Feedback, Notification, ShareGrant, ShareView
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "Not found"}), 404
    grants = ShareGrant.query.filter_by(user_id=user_id).all()
    views = ShareView.query.filter(ShareView.grant_id.in_([g.id for g in grants] or [''])).all()
    return jsonify({
        "account": {**user.admin_dict(), "password": "stored only as a salted hash; not exported",
                    "password_changed_at": user.password_changed_at.isoformat() if user.password_changed_at else None,
                    "has_profile_photo": bool(user.avatar_version)},
        "class_enrollments": [e.to_dict() for e in ClassEnrollment.query.filter_by(user_id=user_id).all()],
        "shares": [g.to_dict() for g in grants],
        "share_views": [{**v.to_dict(), "grant_id": v.grant_id} for v in views],
        "sign_ins": [e.to_dict() for e in LoginEvent.query.filter_by(user_id=user_id)
                     .order_by(LoginEvent.at.desc()).limit(500).all()],
        "notifications": [n.to_dict() for n in Notification.query.filter_by(user_id=user_id)
                          .order_by(Notification.created_at.desc()).limit(500).all()],
        "feedback": [f.to_dict() for f in Feedback.query.filter_by(user_id=user_id).all()],
        "account_activity": [a.to_dict() for a in AdminAudit.query.filter_by(target_id=user_id)
                             .order_by(AdminAudit.created_at.desc()).limit(500).all()],
    }), 200


# --- forgotten password (signed out) ------------------------------------------------------------------------------
# NIST SP 800-63B 6.1.2.3 / OWASP Forgot Password Cheat Sheet: the same answer whether or not the address has an
# account (no account discovery), a short-lived random code sent to the registered address, limited attempts and
# requests, a separate single-use ticket for the new password, every session ended afterwards and the owner told.

RESET_CODE_MINUTES = 10
RESET_TICKET_MINUTES = 15
RESET_MAX_ATTEMPTS = 5
RESET_RESEND_SECONDS = 60
RESET_MAX_CODES_PER_HOUR = 5
RESET_IP_LIMIT, RESET_IP_WINDOW = 20, 15 * 60  # requests per address of the requester, per 15 minutes
_reset_ips = {}


def _reset_key():
    # derived key: a reset ticket can never be used as a sign-in token by any service
    return hashlib.sha256((os.getenv('JWT_SECRET_KEY', '') + ':password-reset').encode()).hexdigest()


def _fingerprint(user):
    # changes as soon as the password changes, so a ticket works once only
    return hashlib.sha256((user.password_hash or '').encode()).hexdigest()[:24]


def _ip_limited():
    ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()
    now = datetime.datetime.utcnow()
    recent = [t for t in _reset_ips.get(ip, []) if (now - t).total_seconds() < RESET_IP_WINDOW]
    recent.append(now)
    _reset_ips[ip] = recent
    return len(recent) > RESET_IP_LIMIT


def _mail_later(to, subject, lines, button=None, code=None):
    """Sends in the background, so the answer takes the same time whether or not the account exists."""
    app = current_app._get_current_object()

    def run():
        with app.app_context():
            send_mail(to, subject, lines, button, code=code)
    threading.Thread(target=run, daemon=True).start()


def _valid_email(email):
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email)) and len(email) <= 120


@account_bp.route('/password/forgot', methods=['POST'])
def forgot_password():
    """Step 1: the e-mail address. A code goes to it only if it belongs to an account; the answer is the same."""
    email = ((request.get_json() or {}).get('email') or '').strip().lower()
    if not _valid_email(email):
        return jsonify({"error": "Enter a valid e-mail address.", "field": "email"}), 400
    if _ip_limited():
        return jsonify({"error": "Too many requests. Please try again in 15 minutes."}), 429
    key = f"pw-reset:{email}"
    now = datetime.datetime.utcnow()
    item = current_app.otp_store.get(key)
    if item and (now - item['sent']).total_seconds() < RESET_RESEND_SECONDS:
        wait = RESET_RESEND_SECONDS - int((now - item['sent']).total_seconds())
        return jsonify({"error": f"Please wait {wait} seconds before asking for another code.", "retry_after": wait}), 429
    history = [t for t in (item or {}).get('history', []) if (now - t).total_seconds() < 3600]
    if len(history) >= RESET_MAX_CODES_PER_HOUR:
        return jsonify({"error": "Too many codes were requested for this address. Try again in an hour."}), 429
    user = User.query.filter_by(email=email).first()
    code = f"{secrets.randbelow(10 ** 6):06d}"
    # stored for unknown addresses as well, so both cases behave the same (a code that can never be used)
    current_app.otp_store[key] = {"otp": code if user else None, "user_id": user.id if user else None, "sent": now,
                                  "attempts": 0, "history": history + [now],
                                  "expires": now + datetime.timedelta(minutes=RESET_CODE_MINUTES)}
    if user:
        _mail_later(user.email, "Your Linguify password reset code",
                    [f"Hello{(' ' + user.full_name.split()[0]) if user.full_name else ''},",
                     "We received a request to reset the password of your Linguify account.",
                     f"Enter this code on the password reset page. It works for {RESET_CODE_MINUTES} minutes and can "
                     "be used once.",
                     "If you did not ask for this, you can ignore this e-mail: your password stays the same. "
                     "Never share this code with anyone, including Linguify staff."], code=code)
    return jsonify({"message": "If an account uses this address, we have sent a six-digit code to it.",
                    "expires_minutes": RESET_CODE_MINUTES, "resend_after": RESET_RESEND_SECONDS}), 200


@account_bp.route('/password/verify', methods=['POST'])
def verify_reset_code():
    """Step 2: the code. A correct code gives a reset ticket for step 3; the code itself is then used up."""
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    code = str(data.get('code') or '').strip()
    key = f"pw-reset:{email}"
    item = current_app.otp_store.get(key)
    now = datetime.datetime.utcnow()
    if not item or item['expires'] < now or item.get('used'):
        return jsonify({"error": "This code has expired or was already used. Ask for a new one.", "code": "expired"}), 400
    if item['attempts'] >= RESET_MAX_ATTEMPTS:
        return jsonify({"error": "Too many wrong codes. Ask for a new one.", "code": "locked"}), 400
    # an unknown address has no code (None) and fails here exactly like a wrong code
    if not item.get('otp') or not secrets.compare_digest(item['otp'], code):
        item['attempts'] += 1
        if item['attempts'] >= RESET_MAX_ATTEMPTS:  # locked; a new code can be asked for after the wait
            return jsonify({"error": "Too many wrong codes. Ask for a new one.", "code": "locked"}), 400
        left = RESET_MAX_ATTEMPTS - item['attempts']
        return jsonify({"error": f"The code is not correct. {left} attempt{'s' if left != 1 else ''} left.",
                        "field": "code", "attempts_left": left}), 400
    user = User.query.get(item['user_id'])
    item['otp'], item['used'] = None, True  # a code works once
    if not user:
        return jsonify({"error": "This code is no longer valid. Ask for a new one.", "code": "expired"}), 400
    ticket = jwt.encode({"purpose": "password_reset", "sub": user.id, "fp": _fingerprint(user),
                         "jti": secrets.token_urlsafe(12),
                         "exp": now + datetime.timedelta(minutes=RESET_TICKET_MINUTES)}, _reset_key(), algorithm="HS256")
    return jsonify({"reset_token": ticket, "expires_minutes": RESET_TICKET_MINUTES}), 200


@account_bp.route('/password/reset', methods=['POST'])
def reset_password():
    """Step 3: the ticket and the new password (typed twice in the form). Every session of the account ends."""
    data = request.get_json() or {}
    try:
        claims = jwt.decode(data.get('reset_token') or '', _reset_key(), algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        return jsonify({"error": "This reset has expired. Please start again.", "code": "expired"}), 400
    except jwt.InvalidTokenError:
        return jsonify({"error": "This reset link is not valid. Please start again.", "code": "invalid"}), 400
    user = User.query.get(claims.get('sub')) if claims.get('purpose') == 'password_reset' else None
    used = current_app.otp_store.setdefault('pw-reset-used', {})
    if not user or claims.get('fp') != _fingerprint(user) or claims.get('jti') in used:
        return jsonify({"error": "This reset was already used. Please start again.", "code": "used"}), 400
    new = data.get('new_password') or ''
    if 'confirm_password' in data and data.get('confirm_password') != new:
        return jsonify({"error": "The two passwords do not match.", "field": "confirm_password"}), 400
    problem = password_problem(new, user)
    if problem:
        return jsonify({"error": problem, "field": "new_password"}), 400
    if check_password_hash(user.password_hash, new):
        return jsonify({"error": "Choose a password different from your previous one.", "field": "new_password"}), 400
    user.password_hash = generate_password_hash(new)
    user.password_changed_at = datetime.datetime.utcnow()
    _bump(user)  # every signed-in device is signed out
    _audit(user, "reset_password_self", {"via": "email_code"})
    add_notice(user.id, 'security', 'Your password was reset',
               'Your password was reset with a code sent to your e-mail, and every sign-in was ended. '
               'If this was not you, contact support at once.', '/settings/security')
    db.session.commit()
    used[claims['jti']] = datetime.datetime.utcnow()
    current_app.otp_store.pop(f"pw-reset:{user.email}", None)
    try:  # the failed sign-in count of this account starts again
        from app.routes.auth_routes import _failures
        _failures.pop(user.email, None)
        if user.username:
            _failures.pop(user.username.lower(), None)
    except Exception:  # noqa: BLE001
        pass
    _mail_later(user.email, "Your Linguify password was reset",
                ["The password of your Linguify account was just reset using a code sent to this e-mail address.",
                 "Every device that was signed in has been signed out.",
                 "If this was not you, reset your password again at once and contact support."],
                ("Sign in", _web("/login")))
    return jsonify({"message": "Your password has been reset. Sign in with your new password."}), 200

