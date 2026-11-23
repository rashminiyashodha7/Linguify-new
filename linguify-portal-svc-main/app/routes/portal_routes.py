from flask import Blueprint, request, jsonify
from app.services.aggregator_svc import PortalAggregator
import jwt
import os

portal_bp = Blueprint('portal', __name__)

def admin_role_required(f):
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return jsonify({"error": "Missing Token"}), 401
        
        try:
            token = auth_header.split(" ")[1]
            payload = jwt.decode(token, os.getenv('JWT_SECRET_KEY'), algorithms=["HS256"])
            if payload['role'] not in ['Teacher', 'Recruiter']:
                return jsonify({"error": "Admin access required"}), 403
        except:
            return jsonify({"error": "Invalid Token"}), 401
            
        return f(*args, **kwargs)
    decorated.__name__ = f.__name__
    return decorated

@portal_bp.route('/class-insights', methods=['GET'])
@admin_role_required
def class_insights():
    data = PortalAggregator.get_class_performance()
    return jsonify(data)

@portal_bp.route('/recruiter/top-talent/<pathway>', methods=['GET'])
@admin_role_required
def get_rankings(pathway):
    data = PortalAggregator.get_candidate_rankings(pathway)
    return jsonify(data)