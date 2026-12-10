"""Join requests: a learner asks a known teacher to be added to a class; the teacher approves or declines.
Temporary accounts (@linguify.test) are created and removed afterwards. No AI calls.

usage (from "Linguify new", with the system running):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\qa\\join_request_test.py [http://127.0.0.1:8080]
"""
import os
import sys
import uuid

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDENTITY = os.path.join(ROOT, "linguify-identity-svc--main")
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080").rstrip("/")
TAG = uuid.uuid4().hex[:6]
sys.path.insert(0, IDENTITY)
os.chdir(IDENTITY)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(IDENTITY, ".env"))
from app import create_app  # noqa: E402
from app.models import db, User  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

app = create_app()
C = f"{BASE}/api/portal/classroom"
results, created = [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""), flush=True)


def make_user(role, n, username=None):
    email = f"qa-jr{n}-{TAG}@linguify.test"
    with app.app_context():
        u = User(email=email, password_hash=generate_password_hash("QaPass!2026"), role=role, is_verified=True,
                 pathway="IELTS", username=username, status="active")
        db.session.add(u)
        db.session.commit()
        uid = u.id
    created.append(uid)
    tok = requests.post(f"{BASE}/api/auth/login", json={"email": email, "password": "QaPass!2026"}).json()["token"]
    return uid, email, {"Authorization": f"Bearer {tok}"}


try:
    tid, temail, T = make_user("Teacher", 1, username=f"qateach{TAG}")
    lid, lemail, L = make_user("University Student", 2)
    _, _, R = make_user("Recruiter", 3)
    r = requests.post(f"{BASE}/api/portal/teacher/classrooms", headers=T, json={"class_name": f"QA class {TAG}"})
    cls = r.json()["classroom"]
    check("teacher creates a class", r.status_code == 201)

    r = requests.get(f"{C}/teachers/find", headers=L, params={"q": temail.upper()})
    found = r.json()
    check("learner finds the teacher by exact e-mail (any case)", r.status_code == 200 and found["teacher"]["id"] == tid)
    check("the class code is not shown to the learner", "class_code" not in str(found["classes"]), found["classes"])
    r = requests.get(f"{C}/teachers/find", headers=L, params={"q": f"@qateach{TAG}"})
    check("learner finds the teacher by @username", r.status_code == 200 and r.json()["teacher"]["id"] == tid)
    r = requests.get(f"{C}/teachers/find", headers=L, params={"q": temail[:-6]})
    check("a partial e-mail finds nobody (no browsing)", r.status_code == 404, r.status_code)
    r = requests.get(f"{C}/teachers/find", headers=L, params={"q": lemail})
    check("a learner account is not found as a teacher", r.status_code == 404, r.status_code)
    r = requests.get(f"{C}/teachers/find", headers=R, params={"q": temail})
    check("a recruiter cannot search teachers", r.status_code == 403, r.status_code)

    r = requests.post(f"{C}/join-requests", headers=L, json={"class_id": cls["id"], "message": "Grade 11 B"})
    req = r.json().get("request", {})
    check("learner asks to join", r.status_code == 201 and req.get("status") == "pending", r.status_code)
    r = requests.post(f"{C}/join-requests", headers=L, json={"class_id": cls["id"]})
    check("a second open request to the same class is refused", r.status_code == 409, r.status_code)
    r = requests.get(f"{C}/join-requests", headers=T)
    rows = r.json()["requests"]
    check("teacher sees the request with the learner and note",
          len(rows) == 1 and rows[0]["learner"]["id"] == lid and rows[0]["message"] == "Grade 11 B")
    r = requests.post(f"{C}/join-requests/{req['id']}/decide", headers=L, json={"decision": "approve"})
    check("a learner cannot approve their own request", r.status_code == 403, r.status_code)

    r = requests.post(f"{C}/join-requests/{req['id']}/decide", headers=T, json={"decision": "approve"})
    check("teacher approves", r.status_code == 200 and r.json()["request"]["status"] == "approved", r.status_code)
    r = requests.get(f"{BASE}/api/portal/teacher/classroom/{cls['class_code']}/students", headers=T)
    check("the learner is now in the class roster", any(s.get("id") == lid for s in r.json().get("students", [])))
    r = requests.get(f"{C}/mine", headers=L)
    check("the class appears in the learner's classes", any(c["class_code"] == cls["class_code"] for c in r.json()["classes"]))
    r = requests.post(f"{C}/join-requests", headers=L, json={"class_id": cls["id"]})
    check("asking again after joining is refused", r.status_code == 409, r.status_code)

    # decline path, with a second class
    cls2 = requests.post(f"{BASE}/api/portal/teacher/classrooms", headers=T, json={"class_name": f"QA class 2 {TAG}"}).json()["classroom"]
    req2 = requests.post(f"{C}/join-requests", headers=L, json={"class_id": cls2["id"]}).json()["request"]
    r = requests.post(f"{C}/join-requests/{req2['id']}/decide", headers=T, json={"decision": "decline"})
    check("teacher declines", r.status_code == 200 and r.json()["request"]["status"] == "declined")
    r = requests.post(f"{C}/join-requests", headers=L, json={"class_id": cls2["id"]})
    check("asking again within 7 days of a decline is refused", r.status_code == 409, r.status_code)
    # cancel path, with a third class
    cls3 = requests.post(f"{BASE}/api/portal/teacher/classrooms", headers=T, json={"class_name": f"QA class 3 {TAG}"}).json()["classroom"]
    req3 = requests.post(f"{C}/join-requests", headers=L, json={"class_id": cls3["id"]}).json()["request"]
    r = requests.delete(f"{C}/join-requests/{req3['id']}", headers=L)
    check("learner cancels an open request", r.status_code == 200 and r.json()["request"]["status"] == "cancelled")
    r = requests.get(f"{C}/join-requests", headers=T)
    check("teacher no longer sees answered or cancelled requests", r.json()["requests"] == [], r.json()["requests"])
finally:
    with app.app_context():
        ids = ",".join(f"'{i}'" for i in created)
        if ids:
            for sql in (f"DELETE FROM class_join_requests WHERE learner_id IN ({ids}) OR teacher_id IN ({ids})",
                        f"DELETE FROM class_enrollments WHERE user_id IN ({ids})",
                        f"DELETE FROM classrooms WHERE teacher_id IN ({ids})",
                        f"DELETE FROM notifications WHERE user_id IN ({ids})",
                        f"DELETE FROM users WHERE id IN ({ids})"):
                try:
                    db.session.execute(db.text(sql))
                    db.session.commit()
                except Exception as e:
                    db.session.rollback()
                    print("cleanup:", str(e).splitlines()[0])
    print(f"\n{sum(results)} of {len(results)} checks passed")
