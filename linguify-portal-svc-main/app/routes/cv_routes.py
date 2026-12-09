"""The learner's CV, kept up to date by the learner and opened by recruiters who may see the learner's profile.

  GET    /api/portal/profile/cv              my CV's details (name, size, date) or null
  PUT    /api/portal/profile/cv              multipart "file": PDF or Word, at most 5 MB; replaces the old one
  DELETE /api/portal/profile/cv              removes it
  GET    /api/portal/profile/cv/file         download my own CV
  GET    /api/portal/recruiter/candidate/<id>/cv   a recruiter downloads it (same rule as opening the candidate)

University students and working professionals only (school students are minors and never shown to recruiters).
The file is checked by its content (not its name), stored encrypted (services/crypto.py) and never shown in the
admin console.
"""
import hashlib
import re
from datetime import datetime
from io import BytesIO

from flask import Blueprint, jsonify, request, send_file

from app.models import LearnerCV, db
from app.services import access, crypto, people
from app.utils.auth_check import require_roles

cv_bp = Blueprint('cv', __name__)
ADULT_LEARNERS = ('University Student', 'Working Professional')
MAX_BYTES = 5 * 1024 * 1024
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _kind(data):
    """The real file type from its first bytes: PDF, Word (.docx) or old Word (.doc)."""
    if data[:5] == b"%PDF-":
        return "application/pdf", ".pdf"
    if data[:4] == b"PK\x03\x04" and b"word/" in data[:4000]:
        return DOCX_MIME, ".docx"
    if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return "application/msword", ".doc"
    return None, None


def _clean_name(name, ext):
    stem = re.sub(r"[^\w\-. ]+", "", (name or "CV").rsplit(".", 1)[0]).strip()[:120] or "CV"
    return stem + ext


def _send(cv, as_name=None):
    data = crypto.decrypt_bytes(cv.data, cv.encrypted)
    return send_file(BytesIO(data), mimetype=cv.mime, as_attachment=True, download_name=as_name or cv.filename,
                     max_age=0)


@cv_bp.route('/api/portal/profile/cv', methods=['GET', 'PUT', 'DELETE'])
@require_roles(*ADULT_LEARNERS)
def my_cv():
    me = request.user.get('user_id')
    cv = LearnerCV.query.get(me)
    if request.method == 'GET':
        return jsonify({"cv": cv.to_dict() if cv else None}), 200
    if request.method == 'DELETE':
        if cv:
            db.session.delete(cv)
            db.session.commit()
        return jsonify({"cv": None}), 200
    f = request.files.get('file')
    if not f:
        return jsonify({"error": "Choose a PDF or Word file."}), 400
    data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        return jsonify({"error": "The file is larger than 5 MB."}), 400
    mime, ext = _kind(data)
    if not mime:
        return jsonify({"error": "Upload your CV as a PDF or Word document (.pdf, .docx or .doc)."}), 400
    if not cv:
        cv = LearnerCV(user_id=me)
        db.session.add(cv)
    cv.filename, cv.mime, cv.size = _clean_name(f.filename, ext), mime, len(data)
    cv.sha256 = hashlib.sha256(data).hexdigest()
    cv.encrypted = crypto.enabled()
    cv.data = crypto.encrypt_bytes(data)
    cv.uploaded_at, cv.downloads = datetime.utcnow(), 0
    db.session.commit()
    return jsonify({"cv": cv.to_dict()}), 200


@cv_bp.route('/api/portal/profile/cv/file', methods=['GET'])
@require_roles(*ADULT_LEARNERS)
def my_cv_file():
    cv = LearnerCV.query.get(request.user.get('user_id'))
    return _send(cv) if cv else (jsonify({"error": "No CV uploaded"}), 404)


@cv_bp.route('/api/portal/recruiter/candidate/<user_id>/cv', methods=['GET'])
@require_roles('Recruiter')
def candidate_cv(user_id):
    """Only for a candidate the recruiter may open (opted-in pool of verified organizations, or an applicant)."""
    me = request.user.get('user_id')
    state = people.recruiter_state(me)
    candidate = access.can_reach(me, user_id, pool=state["verified"])
    cv = LearnerCV.query.get(user_id) if candidate else None
    if not cv:
        return jsonify({"error": "No CV available"}), 404
    cv.downloads = (cv.downloads or 0) + 1
    db.session.commit()
    name = re.sub(r"[^\w\-. ]+", "", candidate.get("full_name") or "Candidate").strip() or "Candidate"
    return _send(cv, f"{name} - CV{'.' + cv.filename.rsplit('.', 1)[-1] if '.' in cv.filename else ''}")


def cv_info(user_id):
    """For the recruiter's candidate view: whether a CV exists and when it was last updated."""
    cv = LearnerCV.query.get(user_id)
    return {"filename": cv.filename, "size": cv.size, "uploaded_at": cv.uploaded_at.isoformat()} if cv else None
