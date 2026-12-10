"""Classes from the learner's side, messages between learners and teachers, and review requests.

Learner classes
  GET    /api/portal/classroom/mine                      classes the learner joined: teacher (name, institution,
                                                         verified badge), unread messages, shared reviews
Messages (both roles; a conversation always belongs to one class, one learner and its teacher)
  GET    /api/portal/classroom/threads                   my conversations, newest first, with unread counts
  POST   /api/portal/classroom/threads                   learner {class_code, subject, body};
                                                         teacher {class_code, student_id, subject, body}
  GET    /api/portal/classroom/threads/<id>              the messages (marks them read for me)
  POST   /api/portal/classroom/threads/<id>/messages     {body}
  DELETE /api/portal/classroom/threads/<id>/messages/<m> delete my own message (a placeholder stays)
  DELETE /api/portal/classroom/threads/<id>              remove the conversation from my list only
  GET    /api/portal/classroom/unread                    unread messages (and waiting reviews for a teacher)
Review requests (a learner asks a class teacher to review one assessment, with its full report)
  POST   /api/portal/classroom/reviews                   learner {session_id, class_code, note}
  GET    /api/portal/classroom/reviews                   learner: mine; teacher: sent to me (?status=)
  GET    /api/portal/classroom/reviews/<id>              the request with the full session report
  POST   /api/portal/classroom/reviews/<id>/review       teacher {parts: [{id, score|null, note}],
                                                         feedback: {overall, strengths, improve, practice}}
  DELETE /api/portal/classroom/reviews/<id>              learner withdraws a request that is still waiting

Privacy: a teacher sees a learner's answers only for classes the learner joined, and a shared session only
through the learner's own request. Learner-teacher contact stays inside the platform (no e-mail addresses are
exchanged). Messages are encrypted at rest (services/crypto.py); administrators see only that a conversation
exists, never its text, unless a participant reports a message (safeguarding):
  POST   /api/portal/classroom/threads/<id>/messages/<m>/report   {reason, detail}
"""
import os
from datetime import datetime, timedelta

import requests
from flask import Blueprint, jsonify, request

from app.models import ClassJoinRequest, ClassMessage, Classroom, MessageReport, ReviewRequest, TeacherInquiry, db
from app.services.email_service import EmailService
from app.utils.auth_check import internal_headers, require_roles

classroom_bp = Blueprint('classroom', __name__, url_prefix='/api/portal/classroom')
IDENTITY_SVC = os.getenv("IDENTITY_SVC_URL", "http://127.0.0.1:5001")
LEARNING_SVC = os.getenv("LEARNING_SVC_URL", "http://127.0.0.1:5004")
LEARNERS = ('School Student', 'University Student', 'Working Professional')
EVERYONE = LEARNERS + ('Teacher',)
MAX_BODY = 4000
PER_HOUR = 60  # messages one person may send in an hour
email_svc = EmailService()


# --- helpers ----------------------------------------------------------------------------------------------------

def _me():
    return request.user.get("user_id"), request.user.get("role")


def _err(message, status=400, **extra):
    return jsonify({"error": message, **extra}), status


def _users(ids):
    ids = [i for i in set(ids) if i]
    if not ids:
        return {}
    try:
        res = requests.post(f"{IDENTITY_SVC}/api/auth/users/batch", json={"ids": ids}, timeout=10,
                            headers=internal_headers())
        return res.json().get("users", {}) if res.status_code == 200 else {}
    except (requests.RequestException, ValueError):
        return {}


def _enrolled_codes(user_id):
    try:
        res = requests.get(f"{IDENTITY_SVC}/api/auth/user/{user_id}/classes", timeout=10, headers=internal_headers())
        data = res.json() if res.status_code == 200 else {}
    except (requests.RequestException, ValueError):
        return None
    return {e["class_code"]: e.get("joined_at") for e in data.get("enrollments", [])} or \
        {c: None for c in data.get("class_codes", [])}


def _is_member(user_id, class_code):
    codes = _enrolled_codes(user_id)
    return codes is not None and class_code in codes


def display_name(u, fallback="Learner"):
    """The name people see: full name, else @username, else the part of the e-mail before @."""
    if not u:
        return fallback
    return u.get("full_name") or (f"@{u['username']}" if u.get("username") else None) or \
        (u.get("email") or "").split("@")[0] or fallback


def _teacher_card(u):
    org = (u or {}).get("organisation") or {}
    return {"id": (u or {}).get("id"), "name": display_name(u, "Teacher"),
            "institution": org.get("name") or (u or {}).get("institution"), "position": org.get("position"),
            "verified": bool(org.get("verified")), "avatar_version": (u or {}).get("avatar_version")}


def _learner_card(u):
    return {"id": (u or {}).get("id"), "name": display_name(u), "username": (u or {}).get("username"),
            "email": (u or {}).get("email"), "role": (u or {}).get("role"),
            "avatar_version": (u or {}).get("avatar_version")}


def _notify(user_id, kind, title, body, path):
    from app.routes.account_routes import notice
    notice(user_id, kind, title, body, path)


def _wants(u, kind="teacher_messages"):
    return bool(u) and (u.get("notify") or {}).get(kind, True)


def _side(thread, user_id):
    if thread.teacher_id == user_id:
        return "teacher"
    if thread.student_id == user_id:
        return "learner"
    return None


def _thread_for(thread_id, user_id):
    t = TeacherInquiry.query.get(thread_id)
    if not t:
        return None, None
    if not t.student_id:  # an older conversation: link it to the learner by e-mail once
        u = _users([user_id]).get(user_id) or {}
        if t.student_email and u.get("email") == t.student_email:
            t.student_id = user_id
            db.session.commit()
    return t, _side(t, user_id)


def _ensure_messages(t):
    """Older conversations (one message and one reply) become messages the first time they are opened."""
    if ClassMessage.query.filter_by(thread_id=t.id).first():
        return
    db.session.add(ClassMessage(thread_id=t.id, sender_id=t.student_id or "", sender_role="learner",
                                body=t.message, created_at=t.created_at))
    if t.reply:
        db.session.add(ClassMessage(thread_id=t.id, sender_id=t.teacher_id, sender_role="teacher", body=t.reply,
                                    created_at=t.replied_at or t.created_at))
    t.last_message_at = t.replied_at or t.created_at
    db.session.commit()


def _unread(t, side):
    seen = t.teacher_read_at if side == "teacher" else t.student_read_at
    other = "learner" if side == "teacher" else "teacher"
    q = ClassMessage.query.filter_by(thread_id=t.id, sender_role=other).filter(ClassMessage.deleted_at.is_(None))
    if seen:
        q = q.filter(ClassMessage.created_at > seen)
    return q.count()


def _class_names(codes):
    rows = Classroom.query.filter(Classroom.class_code.in_(list(set(codes)) or [""])).all()
    return {c.class_code: c for c in rows}


def _add_message(t, sender_id, side, body, kind="text", ref=None, notify=True):
    now = datetime.utcnow()
    other_seen = t.student_read_at if side == "teacher" else t.teacher_read_at
    # e-mail only for the first message the other person has not seen yet, so a conversation never floods a mailbox
    first_unseen = not other_seen or (t.last_message_at or t.created_at) <= other_seen
    msg = ClassMessage(thread_id=t.id, sender_id=sender_id, sender_role=side, body=body[:MAX_BODY], kind=kind, ref=ref,
                       created_at=now)
    db.session.add(msg)
    t.last_message_at = now
    if side == "teacher":
        t.reply, t.replied_at, t.teacher_read_at = body[:MAX_BODY], now, now
        t.hidden_by_student = None  # a new message brings a hidden conversation back
    else:
        t.student_read_at = now
        t.hidden_by_teacher = None
    db.session.commit()
    if notify:
        people = _users([t.teacher_id, t.student_id])
        teacher, learner = people.get(t.teacher_id), people.get(t.student_id)
        cls = Classroom.query.filter_by(class_code=t.class_code).first()
        cname = cls.class_name if cls else t.class_code
        if side == "learner":
            _notify(t.teacher_id, "teacher_messages", f"New message from {display_name(learner)}",
                    f"{cname}: {body[:150]}", f"/portal?tab=messages&thread={t.id}")
            if first_unseen and _wants(teacher) and teacher.get("email"):
                email_svc.send_teacher_inquiry(teacher["email"], display_name(learner), cname, t.subject, body)
        else:
            _notify(t.student_id, "teacher_messages", f"{display_name(teacher, 'Your teacher')} replied",
                    f"{cname}: {body[:150]}", f"/classes?thread={t.id}")
            if first_unseen and _wants(learner) and learner.get("email"):
                email_svc.send_inquiry_reply(learner["email"], cname, t.subject, body,
                                             teacher_name=display_name(teacher, "Your teacher"))
    return msg


def _too_many(user_id):
    since = datetime.utcnow() - timedelta(hours=1)
    return ClassMessage.query.filter(ClassMessage.sender_id == user_id, ClassMessage.created_at >= since).count() \
        >= PER_HOUR


# --- learner classes --------------------------------------------------------------------------------------------

@classroom_bp.route('/mine', methods=['GET'])
@require_roles(*LEARNERS)
def my_classes():
    me, _ = _me()
    codes = _enrolled_codes(me)
    if codes is None:
        return _err("The class service is not available right now.", 503)
    classes = _class_names(codes.keys())
    teachers = _users([c.teacher_id for c in classes.values()])
    threads = TeacherInquiry.query.filter_by(student_id=me).all()
    reviews = ReviewRequest.query.filter_by(learner_id=me).all()
    out = []
    for code, joined in codes.items():
        c = classes.get(code)
        if not c:
            continue
        mine = [t for t in threads if t.class_code == code]
        rv = [r for r in reviews if r.class_code == code and r.status != 'withdrawn']
        out.append({"class_code": code, "class_name": c.class_name, "description": c.description,
                    "joined_at": joined, "teacher": _teacher_card(teachers.get(c.teacher_id)),
                    "unread": sum(_unread(t, "learner") for t in mine if not t.hidden_by_student),
                    "conversations": len([t for t in mine if not t.hidden_by_student]),
                    "reviews": {"waiting": sum(r.status == 'waiting' for r in rv),
                                "reviewed": sum(r.status == 'reviewed' for r in rv)}})
    out.sort(key=lambda x: x["joined_at"] or "", reverse=True)
    return jsonify({"classes": out}), 200


# --- messages ---------------------------------------------------------------------------------------------------

def _thread_view(t, side, people, classes):
    other = people.get(t.student_id if side == "teacher" else t.teacher_id)
    last = ClassMessage.query.filter_by(thread_id=t.id).order_by(ClassMessage.created_at.desc()).first()
    c = classes.get(t.class_code)
    return {"id": t.id, "subject": t.subject, "class_code": t.class_code,
            "class_name": c.class_name if c else t.class_code,
            "with": _learner_card(other) if side == "teacher" else _teacher_card(other),
            "last": {"body": (None if last.deleted_at else last.body[:140]), "deleted": last.deleted_at is not None,
                     "mine": last.sender_role == side, "at": last.created_at.isoformat()} if last else
                    {"body": t.message[:140], "deleted": False, "mine": side == "learner",
                     "at": t.created_at.isoformat()},
            "unread": _unread(t, side), "updated_at": (t.last_message_at or t.created_at).isoformat()}


@classroom_bp.route('/threads', methods=['GET'])
@require_roles(*EVERYONE)
def threads():
    me, role = _me()
    if role == 'Teacher':
        rows = TeacherInquiry.query.filter_by(teacher_id=me).filter(TeacherInquiry.hidden_by_teacher.is_(None))
        side = "teacher"
    else:
        email = (_users([me]).get(me) or {}).get("email")
        # older conversations were stored by e-mail only
        if email:
            for t in TeacherInquiry.query.filter_by(student_email=email, student_id=None).all():
                t.student_id = me
            db.session.commit()
        rows = TeacherInquiry.query.filter_by(student_id=me).filter(TeacherInquiry.hidden_by_student.is_(None))
        side = "learner"
    code = (request.args.get("class_code") or "").strip().upper()
    if code:
        rows = rows.filter_by(class_code=code)
    rows = rows.all()
    for t in rows:
        _ensure_messages(t)
    rows.sort(key=lambda t: t.last_message_at or t.created_at, reverse=True)
    people = _users([t.student_id for t in rows] + [t.teacher_id for t in rows])
    classes = _class_names([t.class_code for t in rows])
    return jsonify({"threads": [_thread_view(t, side, people, classes) for t in rows]}), 200


@classroom_bp.route('/threads', methods=['POST'])
@require_roles(*EVERYONE)
def start_thread():
    me, role = _me()
    data = request.get_json() or {}
    code = str(data.get("class_code") or "").strip().upper()
    subject = str(data.get("subject") or "").strip()[:200] or "Question"
    body = str(data.get("body") or data.get("message") or "").strip()
    if not code or not body:
        return _err("Choose a class and write a message.")
    if len(body) > MAX_BODY:
        return _err(f"Messages can be at most {MAX_BODY} characters.")
    if _too_many(me):
        return _err("You have sent many messages in the last hour. Please wait a little.", 429)
    classroom = Classroom.query.filter_by(class_code=code).first()
    if not classroom:
        return _err("Class not found", 404)
    if role == 'Teacher':
        if classroom.teacher_id != me:
            return _err("Class not found", 404)
        student_id = str(data.get("student_id") or "")
        if not _is_member(student_id, code):
            return _err("This learner is not in the class.", 404)
        learner = _users([student_id]).get(student_id) or {}
        t = TeacherInquiry(teacher_id=me, student_id=student_id, student_email=learner.get("email") or "",
                           class_code=code, subject=subject, message=body, created_at=datetime.utcnow())
        side = "teacher"
    else:
        if not _is_member(me, code):
            return _err("Join the class first: you can message the teacher of a class you have joined.", 403,
                        code="not_enrolled")
        learner = _users([me]).get(me) or {}
        t = TeacherInquiry(teacher_id=classroom.teacher_id, student_id=me, student_email=learner.get("email") or "",
                           class_code=code, subject=subject, message=body, created_at=datetime.utcnow())
        side = "learner"
    db.session.add(t)
    db.session.flush()
    _add_message(t, me, side, body)
    return jsonify({"thread": {"id": t.id}}), 201


@classroom_bp.route('/threads/<thread_id>', methods=['GET'])
@require_roles(*EVERYONE)
def thread(thread_id):
    me, _ = _me()
    t, side = _thread_for(thread_id, me)
    if not side:
        return _err("Not found", 404)
    _ensure_messages(t)
    msgs = ClassMessage.query.filter_by(thread_id=t.id).order_by(ClassMessage.created_at).all()
    if side == "teacher":
        t.teacher_read_at = datetime.utcnow()
    else:
        t.student_read_at = datetime.utcnow()
    db.session.commit()
    people = _users([t.student_id, t.teacher_id])
    classes = _class_names([t.class_code])
    view = _thread_view(t, side, people, classes)
    other_seen = t.student_read_at if side == "teacher" else t.teacher_read_at
    return jsonify({"thread": view, "messages": [m.to_dict(me) for m in msgs],
                    "seen_until": other_seen.isoformat() if other_seen else None}), 200


@classroom_bp.route('/threads/<thread_id>/messages', methods=['POST'])
@require_roles(*EVERYONE)
def post_message(thread_id):
    me, _ = _me()
    t, side = _thread_for(thread_id, me)
    if not side:
        return _err("Not found", 404)
    body = str((request.get_json() or {}).get("body") or "").strip()
    if not body:
        return _err("Write a message first.")
    if len(body) > MAX_BODY:
        return _err(f"Messages can be at most {MAX_BODY} characters.")
    if _too_many(me):
        return _err("You have sent many messages in the last hour. Please wait a little.", 429)
    # a learner who left the class can no longer write in its conversations; the teacher can still answer
    if side == "learner" and not _is_member(me, t.class_code):
        return _err("You left this class, so this conversation is closed.", 403)
    _ensure_messages(t)
    msg = _add_message(t, me, side, body)
    return jsonify({"message": msg.to_dict(me)}), 201


@classroom_bp.route('/threads/<thread_id>/messages/<message_id>', methods=['DELETE'])
@require_roles(*EVERYONE)
def delete_message(thread_id, message_id):
    me, _ = _me()
    t, side = _thread_for(thread_id, me)
    m = ClassMessage.query.filter_by(id=message_id, thread_id=thread_id).first()
    if not side or not m or m.sender_id != me:
        return _err("Not found", 404)
    m.deleted_at = m.deleted_at or datetime.utcnow()
    db.session.commit()
    return jsonify({"message": m.to_dict(me)}), 200


REPORT_REASONS = ('harassment', 'inappropriate', 'spam', 'safety', 'other')


@classroom_bp.route('/threads/<thread_id>/messages/<message_id>/report', methods=['POST'])
@require_roles(*EVERYONE)
def report_message(thread_id, message_id):
    """A participant reports a message from the other person. The administrator can then read that one message
    (safeguarding); nothing else of the conversation becomes visible."""
    me, _ = _me()
    t, side = _thread_for(thread_id, me)
    m = ClassMessage.query.filter_by(id=message_id, thread_id=thread_id).first()
    if not side or not m:
        return _err("Not found", 404)
    if m.sender_id == me:
        return _err("You can delete your own message instead.", 400)
    data = request.get_json() or {}
    reason = data.get("reason") if data.get("reason") in REPORT_REASONS else "other"
    if MessageReport.query.filter_by(message_id=m.id, reporter_id=me).first():
        return jsonify({"reported": True, "message": "You already reported this message."}), 200
    db.session.add(MessageReport(message_id=m.id, thread_id=t.id, reporter_id=me, reported_id=m.sender_id,
                                 reason=reason, detail=str(data.get("detail") or "").strip()[:1000] or None))
    db.session.commit()
    return jsonify({"reported": True, "message": "Thank you. An administrator will look at this message. "
                                                 "Only the reported message is shared with them."}), 201


@classroom_bp.route('/threads/<thread_id>', methods=['DELETE'])
@require_roles(*EVERYONE)
def hide_thread(thread_id):
    me, _ = _me()
    t, side = _thread_for(thread_id, me)
    if not side:
        return _err("Not found", 404)
    if side == "teacher":
        t.hidden_by_teacher = datetime.utcnow()
    else:
        t.hidden_by_student = datetime.utcnow()
    db.session.commit()
    return jsonify({"hidden": True}), 200


@classroom_bp.route('/unread', methods=['GET'])
@require_roles(*EVERYONE)
def unread():
    me, role = _me()
    if role == 'Teacher':
        rows = TeacherInquiry.query.filter_by(teacher_id=me).filter(TeacherInquiry.hidden_by_teacher.is_(None)).all()
        waiting = ReviewRequest.query.filter_by(teacher_id=me, status='waiting').count()
        return jsonify({"messages": sum(_unread(t, "teacher") for t in rows), "reviews_waiting": waiting}), 200
    rows = TeacherInquiry.query.filter_by(student_id=me).filter(TeacherInquiry.hidden_by_student.is_(None)).all()
    return jsonify({"messages": sum(_unread(t, "learner") for t in rows)}), 200


# --- review requests --------------------------------------------------------------------------------------------

def _session_report(user_id, session_id):
    try:
        res = requests.get(f"{LEARNING_SVC}/api/learning/internal/report/{user_id}/{session_id}", timeout=15,
                           headers=internal_headers())
        return res.json() if res.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


def _thread_between(learner_id, teacher_id, code, subject, email):
    t = TeacherInquiry.query.filter_by(student_id=learner_id, teacher_id=teacher_id, class_code=code,
                                       subject=subject).first()
    if not t:
        t = TeacherInquiry(teacher_id=teacher_id, student_id=learner_id, student_email=email or "", class_code=code,
                           subject=subject, message=subject, created_at=datetime.utcnow())
        db.session.add(t)
        db.session.flush()
    return t


@classroom_bp.route('/reviews', methods=['POST'])
@require_roles(*LEARNERS)
def request_review():
    me, _ = _me()
    data = request.get_json() or {}
    session_id = str(data.get("session_id") or "").strip()
    code = str(data.get("class_code") or "").strip().upper()
    note = str(data.get("note") or "").strip()[:1000] or None
    codes = _enrolled_codes(me)
    if codes is None:
        return _err("The class service is not available right now.", 503)
    if not codes:
        return _err("Join your teacher's class first, then share the report with them.", 409, code="not_enrolled")
    if not code and len(codes) == 1:
        code = next(iter(codes))
    if code not in codes:
        return _err("Choose one of your classes.", 400, code="choose_class", classes=list(codes))
    classroom = Classroom.query.filter_by(class_code=code).first()
    if not classroom:
        return _err("Class not found", 404)
    rep = _session_report(me, session_id)
    if not rep:
        return _err("This assessment was not found.", 404)
    existing = ReviewRequest.query.filter_by(learner_id=me, class_code=code, session_id=session_id) \
        .filter(ReviewRequest.status != 'withdrawn').first()
    if existing:
        return jsonify({"request": existing.to_dict(), "message": "Already shared with this class."}), 200
    summary = {"date": rep.get("date"), "score": rep.get("score"), "level": rep.get("level"),
               "pathway": rep.get("pathway"), "track": rep.get("track"), "parts": len(rep.get("parts") or [])}
    people = _users([me, classroom.teacher_id])
    learner, teacher = people.get(me) or {}, people.get(classroom.teacher_id) or {}
    rr = ReviewRequest(learner_id=me, teacher_id=classroom.teacher_id, class_code=code, session_id=session_id,
                       note=note, summary=summary)
    db.session.add(rr)
    t = _thread_between(me, classroom.teacher_id, code, f"Review of my assessment ({summary['date']})",
                        learner.get("email"))
    rr.thread_id = t.id
    db.session.commit()
    _add_message(t, me, "learner", note or "Please review my assessment. The full report is attached.",
                 kind="review_request", ref=rr.id, notify=False)
    _notify(classroom.teacher_id, "review", f"{display_name(learner)} asked for a review",
            f"{classroom.class_name}: assessment of {summary['date']} (CEFR {summary['level']}).",
            f"/portal?tab=reviews&request={rr.id}")
    if _wants(teacher) and teacher.get("email"):
        email_svc.send_teacher_inquiry(teacher["email"], display_name(learner), classroom.class_name,
                                       "Review request", note or "Please review my assessment (full report in Linguify).")
    return jsonify({"request": rr.to_dict(), "teacher": _teacher_card(teacher),
                    "class_name": classroom.class_name}), 201


@classroom_bp.route('/reviews', methods=['GET'])
@require_roles(*EVERYONE)
def list_reviews():
    me, role = _me()
    q = ReviewRequest.query.filter_by(teacher_id=me) if role == 'Teacher' else ReviewRequest.query.filter_by(learner_id=me)
    status = request.args.get("status")
    if status in ('waiting', 'reviewed', 'withdrawn'):
        q = q.filter_by(status=status)
    elif role == 'Teacher':
        q = q.filter(ReviewRequest.status != 'withdrawn')
    code = (request.args.get("class_code") or "").strip().upper()
    if code:
        q = q.filter_by(class_code=code)
    session_id = request.args.get("session_id")
    if session_id:
        q = q.filter_by(session_id=session_id)
    rows = q.order_by(ReviewRequest.created_at.desc()).limit(200).all()
    people = _users([r.learner_id for r in rows] + [r.teacher_id for r in rows])
    classes = _class_names([r.class_code for r in rows])
    return jsonify({"requests": [{**r.to_dict(), "learner": _learner_card(people.get(r.learner_id)),
                                  "teacher": _teacher_card(people.get(r.teacher_id)),
                                  "class_name": classes[r.class_code].class_name if r.class_code in classes else r.class_code}
                                 for r in rows]}), 200


def _own_request(req_id, me, role):
    rr = ReviewRequest.query.get(req_id)
    if not rr or (role == 'Teacher' and rr.teacher_id != me) or (role != 'Teacher' and rr.learner_id != me):
        return None
    return rr


@classroom_bp.route('/reviews/<req_id>', methods=['GET'])
@require_roles(*EVERYONE)
def get_review(req_id):
    me, role = _me()
    rr = _own_request(req_id, me, role)
    if not rr or (role == 'Teacher' and rr.status == 'withdrawn'):
        return _err("Not found", 404)
    rep = _session_report(rr.learner_id, rr.session_id)
    people = _users([rr.learner_id, rr.teacher_id])
    c = Classroom.query.filter_by(class_code=rr.class_code).first()
    return jsonify({"request": rr.to_dict(), "report": rep, "learner": _learner_card(people.get(rr.learner_id)),
                    "teacher": _teacher_card(people.get(rr.teacher_id)),
                    "class_name": c.class_name if c else rr.class_code}), 200


@classroom_bp.route('/reviews/<req_id>', methods=['DELETE'])
@require_roles(*LEARNERS)
def withdraw_review(req_id):
    me, role = _me()
    rr = _own_request(req_id, me, role)
    if not rr:
        return _err("Not found", 404)
    if rr.status != 'waiting':
        return _err("This review is finished, so it cannot be withdrawn.", 409)
    rr.status = 'withdrawn'
    db.session.commit()
    return jsonify({"request": rr.to_dict()}), 200


def _clean(text, size=1500):
    return str(text or "").strip()[:size] or None


@classroom_bp.route('/reviews/<req_id>/review', methods=['POST'])
@require_roles('Teacher')
def submit_review(req_id):
    """The teacher's review of a shared assessment: for each answer, the AI score confirmed or corrected with a
    comment, and overall feedback (what went well, what to improve, what to practise)."""
    me, role = _me()
    rr = _own_request(req_id, me, role)
    if not rr or rr.status == 'withdrawn':
        return _err("Not found", 404)
    data = request.get_json() or {}
    fb = data.get("feedback") or {}
    feedback = {"overall": _clean(fb.get("overall")), "strengths": _clean(fb.get("strengths"), 800),
                "improve": _clean(fb.get("improve"), 800), "practice": _clean(fb.get("practice"), 800)}
    if not feedback["overall"]:
        return _err("Write an overall comment for the learner.", field="overall")
    rep = _session_report(rr.learner_id, rr.session_id) or {}
    part_ids = {p.get("id"): p for p in rep.get("parts") or []}
    teacher = _users([me]).get(me) or {}
    tname = display_name(teacher, "Your teacher")
    changed = []
    for item in data.get("parts") or []:
        pid = item.get("id")
        if pid not in part_ids:
            continue
        note = _clean(item.get("note"), 1000)
        score = item.get("score")
        if score in ("", None) and not note:
            continue
        payload = {"score": part_ids[pid].get("ai_score") if score in ("", None) else score, "note": note or "",
                   "reviewer_id": me, "detail": {"reviewer_name": tname, "request_id": rr.id,
                                                 "class_code": rr.class_code}}
        try:
            res = requests.post(f"{LEARNING_SVC}/api/learning/review/{pid}", json=payload, timeout=15,
                                headers=internal_headers())
        except requests.RequestException:
            return _err("Learning service unavailable", 503)
        if res.status_code != 200:
            return jsonify(res.json()), res.status_code
        if score not in ("", None):
            changed.append({"part": part_ids[pid].get("part"), "from": part_ids[pid].get("ai_score"), "to": score})
    rr.feedback = {**feedback, "changed_scores": changed, "reviewer_name": tname}
    rr.status = 'reviewed'
    rr.reviewed_at = datetime.utcnow()
    db.session.commit()
    t = TeacherInquiry.query.get(rr.thread_id) if rr.thread_id else None
    if t:
        _add_message(t, me, "teacher", feedback["overall"], kind="review", ref=rr.id, notify=False)
    c = Classroom.query.filter_by(class_code=rr.class_code).first()
    _notify(rr.learner_id, "review", f"{tname} reviewed your assessment",
            f"{c.class_name if c else rr.class_code}: {feedback['overall'][:140]}", f"/report/{rr.session_id}")
    learner = _users([rr.learner_id]).get(rr.learner_id)
    if _wants(learner) and learner.get("email"):
        email_svc.send_inquiry_reply(learner["email"], c.class_name if c else rr.class_code,
                                     f"Review of your assessment ({(rr.summary or {}).get('date')})",
                                     feedback["overall"], teacher_name=tname)
    return jsonify({"request": rr.to_dict()}), 200


# --- join requests: a learner asks a teacher they know to add them to a class -----------------------------------
# The learner finds the teacher only by their exact e-mail or @username (no browsing of teachers), sees the names of
# that teacher's classes (never the codes, so the teacher's approval cannot be skipped) and sends a request with an
# optional note. The teacher approves (the learner is enrolled, as with a class code) or declines.

MAX_PENDING = 5            # open requests one learner may have at a time
DECLINE_WAIT = timedelta(days=7)
LOOKUPS_PER_HOUR = 20
_lookups = {}


def _lookup_allowed(user_id):
    now = datetime.utcnow()
    recent = [t for t in _lookups.get(user_id, []) if now - t < timedelta(hours=1)]
    if len(recent) >= LOOKUPS_PER_HOUR:
        _lookups[user_id] = recent
        return False
    _lookups[user_id] = recent + [now]
    return True


def _class_public(c):
    return {"id": c.id, "class_name": c.class_name, "description": c.description}


@classroom_bp.route('/teachers/find', methods=['GET'])
@require_roles(*LEARNERS)
def find_teacher():
    me, _ = _me()
    q = str(request.args.get("q") or "").strip()
    if len(q) < 3:
        return _err("Enter your teacher's e-mail address or @username.")
    if not _lookup_allowed(me):
        return _err("Too many searches. Please try again in an hour.", 429)
    try:
        res = requests.get(f"{IDENTITY_SVC}/api/auth/internal/find-teacher", params={"q": q}, timeout=10,
                           headers=internal_headers())
        teacher = res.json().get("teacher") if res.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return _err("The class service is not available right now.", 503)
    if not teacher:
        return _err("No teacher account has that e-mail address or username. Check it with your teacher.", 404,
                    code="not_found")
    codes = _enrolled_codes(me) or {}
    classes = Classroom.query.filter_by(teacher_id=teacher["id"]).order_by(Classroom.created_at.desc()).all()
    mine = {r.class_id: r for r in ClassJoinRequest.query.filter_by(learner_id=me, teacher_id=teacher["id"])
            .order_by(ClassJoinRequest.created_at).all()}
    out = []
    for c in classes:
        r = mine.get(c.id)
        out.append({**_class_public(c), "member": c.class_code in codes,
                    "request": {"id": r.id, "status": r.status} if r else None})
    return jsonify({"teacher": _teacher_card(teacher), "classes": out}), 200


@classroom_bp.route('/join-requests', methods=['POST'])
@require_roles(*LEARNERS)
def create_join_request():
    me, _ = _me()
    data = request.get_json() or {}
    c = Classroom.query.get(str(data.get("class_id") or ""))
    if not c:
        return _err("Class not found.", 404)
    codes = _enrolled_codes(me)
    if codes is None:
        return _err("The class service is not available right now.", 503)
    if c.class_code in codes:
        return _err("You are already in this class.", 409)
    earlier = ClassJoinRequest.query.filter_by(learner_id=me, class_id=c.id).order_by(
        ClassJoinRequest.created_at.desc()).first()
    if earlier and earlier.status == "pending":
        return _err("You have already asked to join this class. Please wait for the teacher.", 409)
    if earlier and earlier.status == "declined" and earlier.decided_at and \
            datetime.utcnow() - earlier.decided_at < DECLINE_WAIT:
        return _err("The teacher declined your request recently. You can ask again after 7 days, or ask the teacher "
                    "for the class code.", 409)
    if ClassJoinRequest.query.filter_by(learner_id=me, status="pending").count() >= MAX_PENDING:
        return _err(f"You can have at most {MAX_PENDING} open requests. Cancel one or wait for an answer.", 409)
    note = _clean(str(data.get("message") or ""), 500) or None
    r = ClassJoinRequest(learner_id=me, teacher_id=c.teacher_id, class_id=c.id, message=note)
    db.session.add(r)
    db.session.commit()
    learner = _users([me]).get(me)
    _notify(c.teacher_id, "teacher_messages", f"{display_name(learner)} asked to join {c.class_name}",
            note or "Approve or decline the request in your classes.", "/portal?requests=1")
    return jsonify({"request": r.to_dict()}), 201


@classroom_bp.route('/join-requests', methods=['GET'])
@require_roles(*EVERYONE)
def list_join_requests():
    me, role = _me()
    if role == "Teacher":
        rows = ClassJoinRequest.query.filter_by(teacher_id=me, status="pending").order_by(
            ClassJoinRequest.created_at).all()
        people = _users([r.learner_id for r in rows])
    else:
        rows = ClassJoinRequest.query.filter_by(learner_id=me).order_by(
            ClassJoinRequest.created_at.desc()).limit(50).all()
        people = _users([r.teacher_id for r in rows])
    classes = {c.id: c for c in Classroom.query.filter(
        Classroom.id.in_([r.class_id for r in rows] or [""])).all()}
    out = []
    for r in rows:
        c = classes.get(r.class_id)
        if not c:
            continue
        item = {**r.to_dict(), "class": _class_public(c)}
        if role == "Teacher":
            item["learner"] = _learner_card(people.get(r.learner_id))
            item["class"]["class_code"] = c.class_code
        else:
            item["teacher"] = _teacher_card(people.get(r.teacher_id))
        out.append(item)
    return jsonify({"requests": out}), 200


@classroom_bp.route('/join-requests/<req_id>', methods=['DELETE'])
@require_roles(*LEARNERS)
def cancel_join_request(req_id):
    me, _ = _me()
    r = ClassJoinRequest.query.get(req_id)
    if not r or r.learner_id != me:
        return _err("Not found", 404)
    if r.status != "pending":
        return _err("Only an open request can be cancelled.", 409)
    r.status, r.decided_at = "cancelled", datetime.utcnow()
    db.session.commit()
    return jsonify({"request": r.to_dict()}), 200


@classroom_bp.route('/join-requests/<req_id>/decide', methods=['POST'])
@require_roles('Teacher')
def decide_join_request(req_id):
    me, _ = _me()
    r = ClassJoinRequest.query.get(req_id)
    if not r or r.teacher_id != me:
        return _err("Not found", 404)
    if r.status != "pending":
        return _err("This request was already answered or cancelled.", 409)
    decision = str((request.get_json() or {}).get("decision") or "")
    if decision not in ("approve", "decline"):
        return _err("decision must be approve or decline")
    c = Classroom.query.get(r.class_id)
    if not c or c.teacher_id != me:
        return _err("Class not found.", 404)
    if decision == "approve":
        try:
            res = requests.post(f"{IDENTITY_SVC}/api/auth/internal/enroll", timeout=10, headers=internal_headers(),
                                json={"user_id": r.learner_id, "class_code": c.class_code})
        except requests.RequestException:
            return _err("The class service is not available right now.", 503)
        if res.status_code not in (200, 201):
            return _err("This learner account cannot be added to a class.", 409)
    r.status, r.decided_at = ("approved" if decision == "approve" else "declined"), datetime.utcnow()
    db.session.commit()
    teacher = _users([me]).get(me)
    tname = display_name(teacher, "Your teacher")
    if decision == "approve":
        _notify(r.learner_id, "teacher_messages", f"{tname} added you to {c.class_name}",
                "You can now message the teacher and share your assessments with them.", "/classes")
    else:
        _notify(r.learner_id, "teacher_messages", f"{tname} declined your request to join {c.class_name}",
                "Ask your teacher for the class code if you think this was a mistake.", "/classes?tab=classes")
    return jsonify({"request": r.to_dict()}), 200
