from flask import Blueprint, request, jsonify
from app.models import db, Classroom
from app.services.email_service import EmailService
from app.utils.auth_check import require_roles, internal_headers
import requests
import os

teacher_bp = Blueprint('teacher', __name__, url_prefix='/api/portal/teacher')
email_svc = EmailService()

IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")  # IPv4 address avoids the 2 s delay (D03)
ASSESSMENT_SVC = os.getenv("ASSESSMENT_SVC_URL", "http://127.0.0.1:5003")
LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")


def _my_learners(teacher_id):
    """{user_id: {"email", "class_code", "class_name"}} for every learner in the teacher's own classes."""
    learners = {}
    for classroom in Classroom.query.filter_by(teacher_id=teacher_id).all():
        try:
            res = requests.get(f"{IDENTITY_SVC}/api/auth/class-members/{classroom.class_code}", timeout=10,
                               headers=internal_headers())
            members = res.json().get("students", []) if res.status_code == 200 else []
        except requests.RequestException:
            members = []
        for m in members:
            learners.setdefault(m.get("id"), {"email": m.get("email"), "class_code": classroom.class_code,
                                              "class_name": classroom.class_name})
    return learners


@teacher_bp.route('/review-queue', methods=['GET'])
@require_roles('Teacher')
def review_queue():
    """Human in the loop: answers the system flagged (scorer disagreement, unverified quotes, possible
    instruction injection, unverified validation, off topic) wait here for the teacher's decision."""
    learners = _my_learners(request.user.get("user_id"))
    if not learners:
        return jsonify({"items": []}), 200
    try:
        res = requests.post(f"{LEARNING_SVC}/api/learning/review-queue", json={"user_ids": list(learners)},
                            timeout=15, headers=internal_headers())
        items = res.json().get("items", []) if res.status_code == 200 else []
    except requests.RequestException:
        return jsonify({"error": "Learning service unavailable"}), 503
    for item in items:
        item.update(learners.get(item["user_id"], {}))
    return jsonify({"items": items}), 200


@teacher_bp.route('/review/<progress_id>', methods=['POST'])
@require_roles('Teacher')
def submit_review(progress_id):
    """The teacher confirms or corrects the AI score of one of their own learners' answers."""
    teacher_id = request.user.get("user_id")
    try:
        rec = requests.get(f"{LEARNING_SVC}/api/learning/record/{progress_id}", timeout=10, headers=internal_headers())
    except requests.RequestException:
        return jsonify({"error": "Learning service unavailable"}), 503
    if rec.status_code != 200 or rec.json().get("user_id") not in _my_learners(teacher_id):
        return jsonify({"error": "Not found"}), 404
    data = request.get_json() or {}
    res = requests.post(f"{LEARNING_SVC}/api/learning/review/{progress_id}", timeout=10, headers=internal_headers(),
                        json={"score": data.get("score"), "note": data.get("note", ""), "reviewer_id": teacher_id})
    return jsonify(res.json()), res.status_code

@teacher_bp.route('/classrooms', methods=['POST'])
@require_roles('Teacher')  # Fix (D01): teachers only
def create_classroom():
    """Create a new classroom and generate a unique class code."""
    teacher_id = request.user.get("user_id")
    data = request.get_json() or {}
    
    class_name = data.get("class_name")
    if not class_name:
        return jsonify({"error": "class_name is required"}), 400
        
    classroom = Classroom(
        teacher_id=teacher_id,
        class_name=class_name,
        description=data.get("description", "")
    )
    
    db.session.add(classroom)
    db.session.commit()
    
    return jsonify({
        "message": "Classroom created successfully",
        "classroom": classroom.to_dict()
    }), 201


@teacher_bp.route('/classrooms', methods=['GET'])
@require_roles('Teacher')  # Fix (D01): teachers only
def get_teacher_classrooms():
    """Get all classrooms managed by the logged-in teacher."""
    teacher_id = request.user.get("user_id")
    classrooms = Classroom.query.filter_by(teacher_id=teacher_id).all()
    return jsonify({"classrooms": [c.to_dict() for c in classrooms]}), 200


@teacher_bp.route('/invite-student', methods=['POST'])
@require_roles('Teacher')  # Fix (D01): teachers only
def invite_student():
    """
    Sends an email invitation containing the class code to a list of student emails.
    """
    teacher_name = request.user.get("full_name", "Your Instructor")
    data = request.get_json() or {}
    
    class_code = data.get("class_code")
    student_emails = data.get("emails", [])

    if not class_code or not student_emails:
        return jsonify({"error": "class_code and at least one student email are required"}), 400

    classroom = Classroom.query.filter_by(class_code=class_code.strip().upper()).first()
    # Fix (D01): a teacher can only invite to their own classroom
    if not classroom or classroom.teacher_id != request.user.get("user_id"):
        return jsonify({"error": "Classroom not found"}), 404

    # Send invitation email to each student
    sent_status = []
    for email in student_emails:
        success = email_svc.send_class_invitation(
            student_email=email.strip(),
            class_code=classroom.class_code,
            class_name=classroom.class_name,
            teacher_name=teacher_name
        )
        sent_status.append({"email": email, "sent": success})

    return jsonify({
        "message": "Invites processed",
        "class_code": classroom.class_code,
        "results": sent_status
    }), 200


@teacher_bp.route('/classroom/<class_code>/students', methods=['GET'])
@require_roles('Teacher')  # Fix (D01): teachers only
def get_classroom_students(class_code):
    """
    Fetches all enrolled students for a class code and retrieves their color-coded status.
    """
    clean_code = class_code.strip().upper()
    classroom = Classroom.query.filter_by(class_code=clean_code).first()
    # Fix (D01): a teacher can only read their own classroom roster
    if not classroom or classroom.teacher_id != request.user.get("user_id"):
        return jsonify({"error": "Classroom not found"}), 404

    # 1. Fetch enrollments & user IDs from Identity Service
    try:
        res = requests.get(f"{IDENTITY_SVC}/api/auth/class-members/{clean_code}", timeout=10, headers=internal_headers())
        enrolled_users = res.json().get("students", []) if res.status_code == 200 else []
    except Exception as e:
        print(f"Error fetching students from Identity Service: {e}")
        enrolled_users = []

    students_status = []

    # 2. For each student, query Assessment Service for summary score and color code
    for student in enrolled_users:
        user_id = student.get("id")
        try:
            summary_res = requests.get(f"{ASSESSMENT_SVC}/api/assessment/user/{user_id}/summary", timeout=10,
                                       headers=internal_headers())
            summary = summary_res.json() if summary_res.status_code == 200 else {}
        except Exception:
            summary = {}

        # missing data is shown as missing, never as a failing A1/red result (D16)
        students_status.append({
            "id": user_id,
            "email": student.get("email"),
            "full_name": student.get("full_name", student.get("email").split("@")[0]),
            "pathway": student.get("pathway", summary.get("pathway", "CEFR")),
            "overall_score": summary.get("overall_score"),
            "grade_label": summary.get("grade_label", "Unavailable"),
            "status_color": summary.get("status_color", "GREY"),
            "weakness": summary.get("weakness", "N/A"),
            "criteria": summary.get("criteria"),
            "improvement_index": summary.get("improvement_index"),
            "pending_review": summary.get("pending_review", 0),
        })

    return jsonify({
        "classroom": classroom.to_dict(),
        "total_students": len(students_status),
        "students": students_status
    }), 200