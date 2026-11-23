import hmac
import jwt
from flask import request, jsonify
import os

def _decode():
    # Fix (D05): a malformed header returns 401 instead of a server error
    parts = request.headers.get('Authorization', '').split()
    if len(parts) != 2 or parts[0] != 'Bearer':
        return None
    try:
        # All services use the SAME secret key from the .env
        return jwt.decode(parts[1], os.getenv('JWT_SECRET_KEY'), algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return None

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
