import hmac
import os
import threading
import time

import jwt
import requests
from flask import request, jsonify

# Session revocation. Every token carries the user's token version ("tv"). Changing the password, the e-mail
# address, or choosing "sign out everywhere" raises the version in the identity service, so older tokens stop
# working in every service (OWASP ASVS: terminate other sessions after a password change). Services look the
# version up at most once a minute per user; if the identity service cannot be reached the token is accepted
# (availability first; the token still expires after 24 hours).
IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")
VERSION_TTL = 60
_versions = {}
_lock = threading.Lock()
_lookup = None  # the identity service sets a direct database lookup (set_version_lookup)


def set_version_lookup(fn):
    global _lookup
    _lookup = fn


def _current_version(user_id):
    now = time.time()
    with _lock:
        hit = _versions.get(user_id)
    if hit and now - hit[1] < VERSION_TTL:
        return hit[0]
    version = None
    try:
        if _lookup:
            version = _lookup(user_id)
        else:
            res = requests.get(f"{IDENTITY_SVC}/api/auth/internal/token-version/{user_id}", timeout=3,
                               headers=internal_headers())
            if res.status_code == 200:
                version = res.json().get("tv")
            elif res.status_code == 404:
                version = -1  # the account no longer exists: no token is valid
    except Exception:  # noqa: BLE001  the identity service is unreachable: accept (see above)
        return None
    with _lock:
        _versions[user_id] = (version, now)
    return version


def forget_version(user_id):
    with _lock:
        _versions.pop(user_id, None)


def _decode():
    # Fix (D05): a malformed header returns 401 instead of a server error
    parts = request.headers.get('Authorization', '').split()
    if len(parts) != 2 or parts[0] != 'Bearer':
        return None
    try:
        # All services use the SAME secret key from the .env
        data = jwt.decode(parts[1], os.getenv('JWT_SECRET_KEY'), algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return None
    current = _current_version(data.get('user_id'))
    if current is not None and int(data.get('tv', 0)) != current:
        return None  # signed out everywhere, or the password changed since this token was issued
    return data

def validate_token(f):
    def decorated(*args, **kwargs):
        data = _decode()
        if data is None:
            return jsonify({"message": "Token is missing or invalid"}), 401
        request.user = data # Attach user info to the request object
        return f(*args, **kwargs)
    decorated.__name__ = f.__name__
    return decorated

def require_roles(*roles):
    """Fix (D01): the server, not only the web client, checks the caller's role."""
    def wrap(f):
        def decorated(*args, **kwargs):
            data = _decode()
            if data is None:
                return jsonify({"message": "Token is missing or invalid"}), 401
            if data.get('role') not in roles:
                return jsonify({"message": "Your account type cannot use this feature"}), 403
            request.user = data
            return f(*args, **kwargs)
        decorated.__name__ = f.__name__
        return decorated
    return wrap

def is_internal():
    """Fix (D02): service-to-service calls carry the shared INTERNAL_API_KEY. Without a key nothing is internal."""
    key = os.getenv('INTERNAL_API_KEY')
    sent = request.headers.get('X-Internal-Key', '')
    return bool(key) and hmac.compare_digest(sent, key)

def internal_only(f):
    def decorated(*args, **kwargs):
        if not is_internal():
            return jsonify({"message": "Not found"}), 404
        return f(*args, **kwargs)
    decorated.__name__ = f.__name__
    return decorated

def internal_or_roles(*roles):
    """Allows another service (with the internal key) or a logged-in user with one of the roles."""
    def wrap(f):
        def decorated(*args, **kwargs):
            if is_internal():
                return f(*args, **kwargs)
            data = _decode()
            if data is None or data.get('role') not in roles:
                return jsonify({"message": "Not found"}), 404
            request.user = data
            return f(*args, **kwargs)
        decorated.__name__ = f.__name__
        return decorated
    return wrap

def internal_headers():
    """Headers a service adds when it calls another service."""
    return {"X-Internal-Key": os.getenv('INTERNAL_API_KEY', '')}
