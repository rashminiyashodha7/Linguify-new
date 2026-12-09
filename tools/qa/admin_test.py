"""End-to-end checks of the admin console's API through the gateway (no Gemini or Whisper calls).

usage (with Linguify running, from "Linguify new"):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\qa\\admin_test.py [http://127.0.0.1:8080]
Temporary qa-*@linguify.test accounts are created and removed again, with their activity-log rows.
"""
import json
import os
import sys
import uuid

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDENTITY = os.path.join(ROOT, "linguify-identity-svc--main")
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"
PORTAL = f"{BASE}/gw/api/portal/admin"
AUTH = f"{BASE}/api/auth"
TAG = uuid.uuid4().hex[:6]
PASSWORD = "QaPass!2026"

sys.path.insert(0, IDENTITY)
os.chdir(IDENTITY)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(IDENTITY, ".env"))
from app import create_app  # noqa: E402
from app.models import db, User  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

app = create_app()
results, created = [], []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail and not ok else ""), flush=True)


def login(email, password=PASSWORD):
    return requests.post(f"{AUTH}/login", json={"email": email, "password": password})


def make_user(role, pathway="CEFR"):
    email = f"qa-{role.split()[0].lower()}-{TAG}@linguify.test"
    with app.app_context():
        u = User(email=email, password_hash=generate_password_hash(PASSWORD), role=role, pathway=pathway,
                 is_verified=True, full_name=f"QA {role}")
        db.session.add(u)
        db.session.commit()
        uid = u.id
    created.append(uid)
    return uid, email, {"Authorization": f"Bearer {login(email).json()['token']}"}


def audit_actions(headers, target_id):
    r = requests.get(f"{AUTH}/admin/audit", headers=headers, params={"target_id": target_id})
    return [e["action"] for e in r.json().get("entries", [])]


try:
    admin_id, admin_email, A = make_user("Admin")
    learner_id, learner_email, L = make_user("University Student", "IELTS")
    teacher_id, teacher_email, T = make_user("Teacher")
    recruiter_id, _, R = make_user("Recruiter")

    # --- access control: only administrators reach the new endpoints
    for name, call in (("user detail", lambda h: requests.get(f"{PORTAL}/users/{learner_id}/detail", headers=h)),
                       ("classes", lambda h: requests.get(f"{PORTAL}/classes", headers=h)),
                       ("message reports", lambda h: requests.get(f"{PORTAL}/message-reports", headers=h)),
                       ("question banks", lambda h: requests.get(f"{PORTAL}/questions/banks", headers=h)),
                       ("give plan", lambda h: requests.post(f"{PORTAL}/users/{learner_id}/plan", headers=h,
                                                             json={"plan_code": "plus_monthly"}))):
        check(f"a teacher cannot use the admin {name}", call(T).status_code == 403)
    check("a learner cannot read the activity log",
          requests.get(f"{AUTH}/admin/audit", headers=L).status_code == 404)
    check("a learner cannot create accounts",
          requests.post(f"{AUTH}/admin/users", headers=L, json={"email": "x@y.z", "role": "Admin"}).status_code == 404)
    check("the audit log cannot be written from outside",
          requests.post(f"{AUTH}/admin/audit", headers=A, json={"action": "forged"}).status_code == 404)

    # --- creating accounts
    new_email = f"qa-created-{TAG}@linguify.test"
    r = requests.post(f"{AUTH}/admin/users", headers=A, json={"email": new_email, "role": "Teacher",
                                                              "full_name": "QA Created", "pathway": "CEFR"})
    body = r.json()
    if r.status_code == 201:
        created.append(body["user"]["id"])
    temp = body.get("temporary_password") or ""
    check("admin creates a ready-to-use teacher with a temporary password",
          r.status_code == 201 and body["user"]["status"] == "active" and len(temp) >= 16, r.text[:200])
    check("the created teacher can log in at once", login(new_email, temp).status_code == 200)
    check("a duplicate email is refused",
          requests.post(f"{AUTH}/admin/users", headers=A, json={"email": new_email, "role": "Teacher"}).status_code == 409)
    check("an admin account needs a 12-character password",
          requests.post(f"{AUTH}/admin/users", headers=A, json={"email": f"qa-x-{TAG}@linguify.test", "role": "Admin",
                                                                "password": "short123"}).status_code == 400)

    # --- editing, role changes, password reset
    r = requests.patch(f"{AUTH}/admin/users/{recruiter_id}", headers=A, json={"role": "Working Professional",
                                                                             "country": "Sri Lanka"})
    check("admin changes a role and country", r.status_code == 200 and r.json()["user"]["role"] == "Working Professional"
          and r.json()["user"]["country"] == "Sri Lanka", r.text[:200])
    check("an admin cannot change their own account",
          requests.patch(f"{AUTH}/admin/users/{admin_id}", headers=A, json={"role": "Teacher"}).status_code == 400)
    check("an unknown role is refused",
          requests.patch(f"{AUTH}/admin/users/{recruiter_id}", headers=A, json={"role": "Wizard"}).status_code == 400)
    r = requests.post(f"{AUTH}/admin/users/{teacher_id}/reset-password", headers=A)
    new_pw = r.json().get("temporary_password", "")
    check("a password reset replaces the old password",
          r.status_code == 200 and login(teacher_email).status_code == 401 and login(teacher_email, new_pw).status_code == 200)
    T = {"Authorization": f"Bearer {login(teacher_email, new_pw).json()['token']}"}

    # --- classes: the teacher creates one, the learner joins, the admin sees both
    r = requests.post(f"{BASE}/gw/api/portal/teacher/classrooms", headers=T, json={"class_name": f"QA class {TAG}"})
    code = r.json().get("classroom", {}).get("class_code")
    j = requests.post(f"{AUTH}/join-class", headers=L, json={"class_code": code or ""})
    check("setup: teacher creates a class and the learner joins", r.status_code == 201 and j.status_code == 201,
          f"{r.status_code} {j.status_code}")
    rows = requests.get(f"{PORTAL}/classes", headers=A).json().get("classes", [])
    mine = next((c for c in rows if c["class_code"] == code), {})
    check("admin sees every class with its teacher and size",
          mine.get("teacher_email") == teacher_email and mine.get("students") == 1, mine)
    r = requests.get(f"{PORTAL}/classes/{code}/students", headers=A)
    check("admin lists a class's learners", [s["id"] for s in r.json().get("students", [])] == [learner_id], r.text[:200])
    check("admin message list loads", requests.get(f"{PORTAL}/messages", headers=A, params={"status": "unanswered"})
          .status_code == 200)

    # --- data minimisation: a flagged answer is for the learner's teacher; the administrator has no review queue
    progress_id = str(uuid.uuid4())
    with app.app_context():
        db.session.execute(db.text(
            "INSERT INTO user_progress (id, user_id, session_id, part, score, pathway, weakness, timestamp, "
            "flags, needs_review, question, transcript, criteria) VALUES (:id, :u, :s, 'part_1', 6.0, 'IELTS', "
            "'QA', UTC_TIMESTAMP(), :f, 1, 'QA question', 'QA transcript', :c)"),
            {"id": progress_id, "u": learner_id, "s": str(uuid.uuid4()), "f": '["scorer_disagreement"]',
             "c": '{"fluency_coherence": 6, "lexical_resource": 6, "grammar": 6}'})
        db.session.commit()
    check("the administrator has no review queue",
          requests.get(f"{PORTAL}/review-queue", headers=A).status_code == 404
          and requests.post(f"{PORTAL}/review/{progress_id}", headers=A, json={"score": 6.5}).status_code == 404)

    # --- user page and plans
    r = requests.get(f"{PORTAL}/users/{learner_id}/detail", headers=A)
    d = r.json()
    check("the user page combines account, activity, plan and classes",
          r.status_code == 200 and d["user"]["email"] == learner_email and d["learning"]["total_sessions"] == 1
          and d["enrollments"][0]["class_code"] == code and d["entitlement"]["plan_code"] == "free"
          and d["sessions"] == [], {k: type(v).__name__ for k, v in d.items()})
    text = json.dumps(d["learning"])
    check("the user page shows activity only (no scores, transcripts or criteria)",
          d["learning"].get("private") is True and "QA transcript" not in text and "criteria" not in text
          and "current_level" not in text, d["learning"])
    r = requests.post(f"{PORTAL}/users/{learner_id}/plan", headers=A, json={"plan_code": "plus_monthly", "days": 10})
    sub = r.json().get("subscription", {})
    check("admin gives a learner a plan", r.status_code == 201 and sub.get("granted_by_admin"), r.text[:200])
    ent = requests.get(f"{BASE}/api/billing/me", headers=L).json()
    check("the learner's allowance follows the given plan", ent.get("plan_code") == "plus_monthly", ent)
    check("a plan for another account type is refused",
          requests.post(f"{PORTAL}/users/{teacher_id}/plan", headers=A, json={"plan_code": "plus_monthly"}).status_code == 400)
    r = requests.post(f"{PORTAL}/subscriptions/{sub.get('id')}/cancel", headers=A)
    check("admin cancels the plan and the learner is back on Free", r.status_code == 200 and
          requests.get(f"{BASE}/api/billing/me", headers=L).json().get("plan_code") == "free")
    rev = requests.get(f"{PORTAL}/overview", headers=A).json()
    check("a given plan creates no payment (no revenue)",
          all(p["user_id"] != learner_id for p in requests.get(f"{PORTAL}/payments", headers=A).json()["payments"]))
    check("the overview includes daily revenue and the billing mode",
          "revenue_per_day_30d" in rev["billing"] and "billing_dev_mode" in rev.get("settings", {}))

    # --- questions
    banks = requests.get(f"{PORTAL}/questions/banks", headers=A).json()
    check("admin reads the question banks", all(len(banks.get(p, [])) > 0 for p in ("part_1", "part_2", "part_3")))
    r = requests.get(f"{PORTAL}/questions/recent", headers=A, params={"limit": 5})
    check("admin reads recent generated questions", r.status_code == 200 and isinstance(r.json().get("tasks"), list))

    # --- exports
    r = requests.get(f"{AUTH}/admin/users/export", headers=A, params={"q": TAG})
    check("users export as CSV", r.status_code == 200 and r.headers["Content-Type"].startswith("text/csv")
          and learner_email in r.text)
    r = requests.get(f"{PORTAL}/payments/export", headers=A)
    check("payments export as CSV", r.status_code == 200 and r.headers["Content-Type"].startswith("text/csv"))

    # --- activity log
    acts = audit_actions(A, learner_id)
    check("the activity log records plan actions", {"grant_plan", "cancel_plan"} <= set(acts), acts)
    check("the activity log records role changes", "change_role" in audit_actions(A, recruiter_id))
    check("the activity log records password resets", "reset_password" in audit_actions(A, teacher_id))

    # --- erasure removes the person from the log too (PDPA)
    r = requests.post(f"{PORTAL}/users/{learner_id}/erase", headers=A)
    entries = requests.get(f"{AUTH}/admin/audit", headers=A, params={"target_id": learner_id}).json()["entries"]
    check("after erasure the log keeps the actions but not the email",
          r.status_code == 200 and "erase_user" in [e["action"] for e in entries]
          and all(e["target_email"] is None for e in entries), entries[:2])
    check("the erased user's page is gone", requests.get(f"{PORTAL}/users/{learner_id}/detail", headers=A)
          .status_code == 404)
finally:
    with app.app_context():
        ids = ",".join(f"'{i}'" for i in created)
        if ids:
            for sql in (f"DELETE FROM class_enrollments WHERE user_id IN ({ids})",
                        f"DELETE FROM user_progress WHERE user_id IN ({ids})",
                        f"DELETE FROM user_roadmaps WHERE user_id IN ({ids})",
                        f"DELETE FROM teacher_inquiries WHERE teacher_id IN ({ids})",
                        f"DELETE FROM classrooms WHERE teacher_id IN ({ids})",
                        f"DELETE FROM usage_events WHERE user_id IN ({ids})",
                        f"DELETE FROM subscriptions WHERE user_id IN ({ids})",
                        f"DELETE FROM payments WHERE user_id IN ({ids})",
                        f"DELETE FROM admin_audit WHERE actor_id IN ({ids}) OR target_id IN ({ids})",
                        f"DELETE FROM users WHERE id IN ({ids})"):
                try:
                    db.session.execute(db.text(sql))
                except Exception as e:
                    print("cleanup:", e)
            db.session.commit()
    passed = sum(ok for _, ok in results)
    print(f"\n{passed} of {len(results)} checks passed")
    sys.exit(0 if passed == len(results) else 1)
