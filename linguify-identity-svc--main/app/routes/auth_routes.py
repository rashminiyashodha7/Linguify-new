import secrets
from flask import Blueprint, request, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from app.models import db, User, ClassEnrollment, LEARNER_ROLES, STAFF_ROLES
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
MAX_OTP_ATTEMPTS = 5
OTP_RESEND_SECONDS = 60

@auth_bp.route('/send-otp', methods=['POST'])
def send_otp():
    data = request.get_json() or {}
    email = data.get('email', '').strip().lower()

    if not email:
        return jsonify({"error": "Email is required"}), 400

    # Check if email is already registered
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already registered"}), 409

    # Limit how often a code can be sent to one address, so the endpoint cannot be used to flood a mailbox
    previous = current_app.otp_store.get(email)
    now = datetime.datetime.utcnow()
    if previous and (now - previous['sent']).total_seconds() < OTP_RESEND_SECONDS:
        return jsonify({"error": "Please wait a minute before requesting another code"}), 429

    # Generate 6-digit OTP with a cryptographically secure generator
    otp = f"{secrets.randbelow(900000) + 100000}"

    # Store OTP with a 10-minute expiry
    current_app.otp_store[email] = {
        'otp': otp,
        'expires': now + datetime.timedelta(minutes=10),
        'sent': now,
        'attempts': 0
    }

    # Send verification email
    try:
        msg = Message(
            subject="Linguify - Verify Your Email Address",
            recipients=[email],
            body=f"Your email verification code for Linguify is: {otp}\n\nThis code will expire in 10 minutes."
        )
        current_app.mail.send(msg)
        return jsonify({"message": "Verification code sent to your email"}), 200
    except Exception as e:
        print("Mail error:", str(e))
        return jsonify({"error": "Failed to send email. Ensure the address is valid."}), 400

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    email = data.get('email', '').strip().lower()
    otp_entered = data.get('otp', '').strip()

    if not email or not data.get('password') or not data.get('role') or not otp_entered:
        return jsonify({"error": "Missing required fields or OTP"}), 400

    if data['role'] not in ROLES:
        return jsonify({"error": "Unknown role"}), 400

    # Validate OTP
    stored_data = current_app.otp_store.get(email)
    if not stored_data:
        return jsonify({"error": "No verification code requested for this email"}), 400

    if datetime.datetime.utcnow() > stored_data['expires']:
        current_app.otp_store.pop(email, None)
        return jsonify({"error": "Verification code expired. Request a new one."}), 400

    if not secrets.compare_digest(stored_data['otp'], otp_entered):
        # A code is discarded after a few wrong guesses
        stored_data['attempts'] = stored_data.get('attempts', 0) + 1
        if stored_data['attempts'] >= MAX_OTP_ATTEMPTS:
            current_app.otp_store.pop(email, None)
            return jsonify({"error": "Too many wrong codes. Request a new one."}), 400
        return jsonify({"error": "Invalid verification code"}), 400

    # OTP is valid — remove it from store and create user
    current_app.otp_store.pop(email, None)

    if len(data['password']) < 8:
        return jsonify({"error": "Use a password of at least 8 characters"}), 400

    pathway = determine_pathway(data.get('goal'))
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
        ui_language=data.get('ui_language') if data.get('ui_language') in LANGUAGES else None
    )
    db.session.add(user)
    db.session.commit()

    if staff:
        return jsonify({"pending": True, "user": user.to_dict(),
                        "message": "Your account was created and is waiting for approval by an administrator."}), 201
    return jsonify({"token": _token_for(user), "user": user.to_dict()}), 201


def _token_for(user):
    return jwt.encode({
        'user_id': user.id,
        'role': user.role,
        'pathway': user.pathway,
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

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    # Fix (D10): missing credentials return 400 instead of a server error
    if not data.get('email') or not data.get('password'):
        return jsonify({"error": "Email and password are required"}), 400
    user = User.query.filter_by(email=data.get('email').strip().lower()).first()
    if user and check_password_hash(user.password_hash, data.get('password')):
        if user.status == 'pending':
            return jsonify({"error": "Your account is waiting for approval by an administrator.",
                            "code": "pending"}), 403
        if user.status == 'suspended':
            return jsonify({"error": "This account has been suspended. Please contact support.",
                            "code": "suspended"}), 403
        user.last_login_at = datetime.datetime.utcnow()
        db.session.commit()
        return jsonify({"token": _token_for(user), "user": user.to_dict()})
    return jsonify({"error": "Invalid email or password"}), 401

# Endpoint for students to join a teacher's classroom via class_code
@auth_bp.route('/join-class', methods=['POST'])
def join_class():
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return jsonify({"error": "Unauthorized"}), 401

    token = auth_header.split(" ")[1]
    try:
        payload = jwt.decode(token, os.getenv('JWT_SECRET_KEY'), algorithms=['HS256'])
        user_id = payload.get('user_id')
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return jsonify({"error": "Invalid or expired token"}), 401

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

def _token_user():
    parts = request.headers.get("Authorization", "").split()
    if len(parts) != 2 or parts[0] != "Bearer":
        return None
    try:
        payload = jwt.decode(parts[1], os.getenv('JWT_SECRET_KEY'), algorithms=['HS256'])
    except jwt.InvalidTokenError:
        return None
    return User.query.get(payload.get('user_id'))


@auth_bp.route('/privacy', methods=['GET', 'PUT'])
def privacy():
    """The learner decides whether recruiters may see their profile (opt-in, off by default).
    School students are treated as minors and cannot be listed for recruiters."""
    user = _token_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if request.method == 'PUT':
        wanted = bool((request.get_json() or {}).get('recruiter_visible'))
        if wanted and not user.can_share_with_recruiters:
            return jsonify({"error": "School student profiles are never shown to recruiters."}), 403
        user.recruiter_visible = wanted
        user.visibility_updated_at = datetime.datetime.utcnow()
        db.session.commit()
    return jsonify({"recruiter_visible": bool(user.recruiter_visible),
                    "can_share": user.can_share_with_recruiters,
                    "updated_at": user.visibility_updated_at.isoformat() if user.visibility_updated_at else None}), 200


@auth_bp.route('/profile', methods=['GET', 'PUT'])
def profile():
    """The signed-in user's own name, country and interface language."""
    user = _token_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if request.method == 'PUT':
        data = request.get_json() or {}
        if 'full_name' in data:
            user.full_name = (data.get('full_name') or '').strip()[:120] or None
        if 'country' in data:
            user.country = (data.get('country') or '').strip()[:60] or None
        if data.get('ui_language') in LANGUAGES:
            user.ui_language = data['ui_language']
        db.session.commit()
    return jsonify({"user": user.to_dict()}), 200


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


@auth_bp.route('/admin/users', methods=['GET'])
@admin_only
def admin_users():
    q = (request.args.get('q') or '').strip().lower()
    query = User.query
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(User.email.ilike(like), User.full_name.ilike(like)))
    if request.args.get('role'):
        query = query.filter(User.role == request.args['role'])
    if request.args.get('status'):
        query = query.filter(User.status == request.args['status'])
    total = query.count()
    page = max(1, int(request.args.get('page', 1) or 1))
    per_page = min(100, max(1, int(request.args.get('per_page', 25) or 25)))
    users = query.order_by(User.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    return jsonify({"total": total, "page": page, "per_page": per_page,
                    "users": [u.admin_dict() for u in users]}), 200


@auth_bp.route('/admin/users/<user_id>', methods=['PATCH'])
@admin_only
def admin_update_user(user_id):
    """Approve, suspend or reactivate an account. Admins cannot change their own account here."""
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "Not found"}), 404
    if request.admin and request.admin.id == user.id:
        return jsonify({"error": "You cannot change your own account"}), 400
    status = (request.get_json() or {}).get('status')
    if status not in ('active', 'suspended'):
        return jsonify({"error": "status must be active or suspended"}), 400
    user.status = status
    db.session.commit()
    return jsonify({"user": user.admin_dict()}), 200


@auth_bp.route('/admin/users/<user_id>', methods=['DELETE'])
@internal_only  # only through the portal's erasure process, which also removes the user's other data
def admin_delete_user(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({"status": "not found"}), 200
    ClassEnrollment.query.filter_by(user_id=user_id).delete()
    email = user.email
    db.session.delete(user)
    db.session.commit()
    return jsonify({"status": "deleted", "email": email}), 200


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
    codes = [e.class_code for e in ClassEnrollment.query.filter_by(user_id=user_id).all()]
    return jsonify({"user_id": user_id, "class_codes": codes}), 200

# In Identity Service (auth_routes.py)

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