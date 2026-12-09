from flask import Blueprint, request, jsonify
from app.models import db, Classroom, TeacherInquiry
from app.services.email_service import EmailService
from app.utils.auth_check import require_roles, internal_headers
import os
import requests
from datetime import datetime
import uuid

student_portal_bp = Blueprint('student_portal', __name__, url_prefix='/api/portal/student')
email_svc = EmailService()
IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")

# @student_portal_bp.route('/contact-teacher', methods=['POST'])
# @validate_token
# def contact_teacher():
#     """Allows an enrolled student to send a message/inquiry to their classroom teacher."""
#     data = request.get_json() or {}
#     student_email = request.user.get('email')
#     class_code = data.get('class_code')
#     subject = data.get('subject', 'General Question')
#     message = data.get('message')

#     if not class_code or not message:
#         return jsonify({"error": "class_code and message are required"}), 400

#     # Verify classroom exists
#     clean_code = class_code.strip().upper()
#     classroom = Classroom.query.filter_by(class_code=clean_code).first()
#     if not classroom:
#         return jsonify({"error": "Classroom not found"}), 404

#     # Save inquiry in DB
#     inquiry = TeacherInquiry(
#         teacher_id=classroom.teacher_id,
#         student_email=student_email,
#         class_code=clean_code,
#         subject=subject,
#         message=message
#     )
#     print(inquiry.class_code)
#     print(inquiry.teacher_id)
#     db.session.add(inquiry)
#     db.session.commit()

#     # Attempt to fetch teacher email from Identity Service or fallback
#     teacher_email = "teacher@linguify.ai"
#     try:
#         res = requests.get(f"{IDENTITY_SVC}/api/auth/user/{classroom.teacher_id}", timeout=5, headers=internal_headers())
#         if res.status_code == 200:
#             teacher_email = res.json().get("email", teacher_email)
#             print(teacher_email)
#     except Exception:
#         print('Triggered')
#         pass

#     # Send email notification to teacher
#     email_svc.send_teacher_inquiry(
#         teacher_email=teacher_email,
#         student_email=student_email,
#         class_name=classroom.class_name,
#         subject=subject,
#         message_body=message
#     )

#     return jsonify({"message": "Message sent successfully to your instructor!"}), 201

@student_portal_bp.route('/contact-teacher', methods=['POST'])
@require_roles('School Student', 'University Student', 'Working Professional')
def contact_teacher():
    """Allows an enrolled student to send a message/inquiry to their classroom teacher."""
    data = request.get_json() or {}
    
    # 1. Safely extract user info from the validated token payload
    user_info = getattr(request, 'user', {}) or {}
    student_email = user_info.get('email')
    user_id = user_info.get('user_id') or user_info.get('sub')

    # 2. If the token only contains user_id, fetch the email from Identity Service
    if not student_email and user_id:
        try:
            res = requests.get(f"{IDENTITY_SVC}/api/auth/user/{user_id}", timeout=5, headers=internal_headers())
            if res.status_code == 200:
                student_email = res.json().get('email')
        except Exception as e:
            print(f"Failed to fetch student email from identity-svc: {e}")

    if not student_email:
        return jsonify({"error": "Student email could not be authenticated from token."}), 400

    class_code = data.get('class_code')
    subject = data.get('subject', 'General Question')
    message = data.get('message')

    if not class_code or not message:
        return jsonify({"error": "class_code and message are required"}), 400

    # Verify classroom exists
    clean_code = class_code.strip().upper()
    classroom = Classroom.query.filter_by(class_code=clean_code).first()
    if not classroom:
        return jsonify({"error": "Classroom not found"}), 404

    # Only learners enrolled in the class can message its teacher
    try:
        res = requests.get(f"{IDENTITY_SVC}/api/auth/class-members/{clean_code}", timeout=5, headers=internal_headers())
        members = {s.get("id") for s in res.json().get("students", [])} if res.status_code == 200 else set()
    except Exception:
        members = set()
    if user_id not in members:
        return jsonify({"error": "You can only message the teacher of a class you have joined"}), 403

    # Save inquiry in DB
    inquiry = TeacherInquiry(
        id=str(uuid.uuid4()),
        teacher_id=classroom.teacher_id,
        student_email=student_email,
        class_code=clean_code,
        subject=subject,
        message=message,
        created_at=datetime.utcnow()
    )
    
    db.session.add(inquiry)
    db.session.commit()

    # Attempt to fetch teacher email from Identity Service or fallback
    teacher_email, wants = "teacher@linguify.ai", True
    try:
        res = requests.get(f"{IDENTITY_SVC}/api/auth/user/{classroom.teacher_id}", timeout=5, headers=internal_headers())
        if res.status_code == 200:
            teacher_email = res.json().get("email", teacher_email)
            wants = (res.json().get("notify") or {}).get("teacher_messages", True)
    except Exception:
        pass

    # Send email notification to teacher (unless they switched these e-mails off in Settings)
    wants and email_svc.send_teacher_inquiry(
        teacher_email=teacher_email,
        student_email=student_email,
        class_name=classroom.class_name,
        subject=subject,
        message_body=message
    )

    from app.routes.account_routes import notice
    notice(classroom.teacher_id, "teacher_messages", f"New message from a learner in {classroom.class_name}",
           subject[:200], "/portal")
    return jsonify({"message": "Message sent successfully to your instructor!"}), 201

@student_portal_bp.route('/inquiries/<teacher_id>', methods=['GET'])
@require_roles('Teacher')
def get_teacher_inquiries(teacher_id):
    """Allows teachers to view inquiries sent by students for their classes."""
    # A teacher can read only their own messages, whatever id is placed in the address
    if teacher_id != request.user.get('user_id'):
        return jsonify({"error": "Not found"}), 404
    inquiries = TeacherInquiry.query.filter_by(teacher_id=teacher_id).order_by(TeacherInquiry.created_at.desc()).all()
    return jsonify({"inquiries": [i.to_dict() for i in inquiries]}), 200


def _wants_mail(email, kind):
    """The learner's e-mail preference (Settings); e-mail is sent when it cannot be looked up."""
    try:
        res = requests.get(f"{IDENTITY_SVC}/api/auth/admin/users", params={"q": email, "per_page": 5}, timeout=5,
                           headers=internal_headers())
        for u in (res.json().get("users") or []) if res.status_code == 200 else []:
            if u.get("email") == email:
                return (u.get("notify") or {}).get(kind, True)
    except Exception:  # noqa: BLE001
        pass
    return True


@student_portal_bp.route('/inquiries/<inquiry_id>/reply', methods=['POST'])
@require_roles('Teacher')
def reply_to_inquiry(inquiry_id):
    """Teacher quick feedback (thesis 3.6.7): the reply is stored with the message and e-mailed to the learner."""
    inquiry = TeacherInquiry.query.get(inquiry_id)
    if not inquiry or inquiry.teacher_id != request.user.get('user_id'):
        return jsonify({"error": "Not found"}), 404
    reply = ((request.get_json() or {}).get('reply') or '').strip()
    if not reply:
        return jsonify({"error": "reply is required"}), 400
    inquiry.reply = reply[:4000]
    inquiry.replied_at = datetime.utcnow()
    db.session.commit()
    classroom = Classroom.query.filter_by(class_code=inquiry.class_code).first()
    if _wants_mail(inquiry.student_email, "teacher_messages"):
        email_svc.send_inquiry_reply(inquiry.student_email, classroom.class_name if classroom else inquiry.class_code,
                                     inquiry.subject, inquiry.reply)
    from app.routes.account_routes import notice
    notice(None, "teacher_messages", "Your teacher replied",
           f"Re: {inquiry.subject}"[:200], "/dashboard", email=inquiry.student_email)
    return jsonify({"message": "Reply sent", "inquiry": inquiry.to_dict()}), 200


@student_portal_bp.route('/my-inquiries', methods=['GET'])
@require_roles('School Student', 'University Student', 'Working Professional')
def my_inquiries():
    """The learner's own messages and the teachers' replies."""
    try:
        res = requests.get(f"{IDENTITY_SVC}/api/auth/user/{request.user.get('user_id')}", timeout=5,
                           headers=internal_headers())
        email = res.json().get('email') if res.status_code == 200 else None
    except Exception:
        email = None
    if not email:
        return jsonify({"inquiries": []}), 200
    items = TeacherInquiry.query.filter_by(student_email=email).order_by(TeacherInquiry.created_at.desc()).all()
    return jsonify({"inquiries": [i.to_dict() for i in items]}), 200