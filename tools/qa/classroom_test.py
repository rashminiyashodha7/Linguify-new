"""End-to-end check of classes, messages, teacher reviews, notifications, teacher verification and job suggestions,
through the gateway, with temporary accounts (@linguify.test, which never receive mail) that are removed afterwards.

A three-part assessment session is written directly for the temporary learner (no Whisper or Gemini needed).

usage (from "Linguify new", with the system running):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\qa\\classroom_test.py [http://127.0.0.1:8080]
"""
import datetime
import json
import os
import sys
import uuid

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDENTITY = os.path.join(ROOT, "linguify-identity-svc--main")
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"
TAG = uuid.uuid4().hex[:6]
sys.path.insert(0, IDENTITY)
os.chdir(IDENTITY)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(IDENTITY, ".env"))
from app import create_app  # noqa: E402
from app.models import db, User  # noqa: E402
from app.routes.auth_routes import _token_for  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

app = create_app()
results, created = [], []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""), flush=True)


def make_user(role, name, username):
    with app.app_context():
        u = User(email=f"qa-{username}-{TAG}@linguify.test", password_hash=generate_password_hash(uuid.uuid4().hex),
                 role=role, pathway="IELTS" if role == "Working Professional" else "CEFR", is_verified=True,
                 status="active", full_name=name, username=f"qa{username}{TAG}")
        db.session.add(u)
        db.session.commit()
        created.append(u.id)
        return u.id, {"Authorization": f"Bearer {_token_for(u)}"}


def seed_session(user_id):
    """One CEFR session of three parts (scores 58, 62, 60) for the learner."""
    sid, now = str(uuid.uuid4()), datetime.datetime.utcnow()
    with app.app_context():
        for i, (part, score) in enumerate((("part_1", 58), ("part_2", 62), ("part_3", 60))):
            db.session.execute(db.text(
                "INSERT INTO user_progress (id, user_id, session_id, score, pathway, weakness, timestamp, criteria, "
                "question, transcript, feedback, needs_review, part) VALUES (:id, :u, :s, :sc, 'CEFR', 'grammar', :t, "
                ":c, :q, :tr, :f, 0, :p)"),
                {"id": str(uuid.uuid4()), "u": user_id, "s": sid, "sc": score, "t": now + datetime.timedelta(seconds=i),
                 "c": json.dumps({"fluency_coherence": score + 4, "lexical_resource": score, "grammar": score - 4}),
                 "q": "Do you work or are you a student? | What do you like about it?",
                 "tr": "I am a student at university and I like the group projects very much.",
                 "f": "Clear answer with simple linking.", "p": part})
        db.session.commit()
    return sid


P = f"{BASE}/gw/api/portal"
A = f"{BASE}/api/auth"
try:
    teacher, T = make_user("Teacher", "Nimali Perera", "teacher")
    learner, L = make_user("University Student", "Kasun Silva", "learner")
    admin, AD = make_user("Admin", "QA Admin", "admin")

    # --- teacher verification (item 5) ---
    r = requests.get(f"{A}/institutions", headers=T)
    check("known Sri Lankan institutions are listed", r.status_code == 200 and len(r.json()["institutions"]) > 20)
    r = requests.put(f"{A}/organisation", headers=T, json={"name": "University of Colombo", "type": "university",
                                                           "position": "Lecturer in English", "website": "https://cmb.ac.lk",
                                                           "declaration": True})
    org = r.json().get("organisation", {}) if r.status_code == 200 else {}
    check("a teacher with a personal e-mail can declare their institution", r.status_code == 200 and org.get("submitted"))
    check("the institution is recognised from the list", (org.get("known") or {}).get("name") == "University of Colombo", org.get("known"))
    r = requests.patch(f"{A}/admin/users/{teacher}", headers=AD, json={"org_verified": True})
    check("verification is refused before any check is recorded", r.status_code == 400, r.status_code)
    r = requests.patch(f"{A}/admin/users/{teacher}", headers=AD, json={"teacher_checks": {"staff_page": True, "note": "QA"},
                                                                       "org_verified": True})
    check("with a recorded check the teacher is verified", r.status_code == 200 and r.json()["user"]["organisation"]["verified"])

    # --- classes (item 11) ---
    r = requests.post(f"{P}/teacher/classrooms", headers=T, json={"class_name": "QA English", "description": "test"})
    code = r.json()["classroom"]["class_code"] if r.status_code in (200, 201) else None
    check("teacher creates a class", bool(code), r.status_code)
    r = requests.post(f"{A}/join-class", headers=T, json={"class_code": code})
    check("a teacher cannot join a class as a learner", r.status_code == 403, r.status_code)
    r = requests.post(f"{A}/join-class", headers=L, json={"class_code": code})
    check("university student joins the class", r.status_code in (200, 201), r.status_code)
    r = requests.get(f"{P}/classroom/mine", headers=L)
    mine = r.json().get("classes", []) if r.status_code == 200 else []
    check("learner sees the class with a verified teacher card", len(mine) == 1 and mine[0]["teacher"].get("verified")
          and mine[0]["teacher"].get("name") == "Nimali Perera", mine[0]["teacher"] if mine else r.status_code)

    # --- conversation (item 12): several messages each way, names, delete ---
    r = requests.post(f"{P}/classroom/threads", headers=L, json={"class_code": code, "subject": "Part 2", "body": "Hello teacher"})
    tid = r.json()["thread"]["id"] if r.status_code in (200, 201) else None
    check("learner starts a conversation", bool(tid), r.status_code)
    ok = True
    for i in range(3):
        a = requests.post(f"{P}/classroom/threads/{tid}/messages", headers=T, json={"body": f"Teacher reply {i}"})
        b = requests.post(f"{P}/classroom/threads/{tid}/messages", headers=L, json={"body": f"Learner message {i}"})
        ok = ok and a.status_code in (200, 201) and b.status_code in (200, 201)
    check("both sides keep writing after the first reply (3 rounds)", ok)
    r = requests.get(f"{P}/classroom/threads", headers=T)
    th = (r.json().get("threads") or [{}])[0] if r.status_code == 200 else {}
    check("teacher sees the learner's name and username, not only the e-mail",
          th.get("with", {}).get("name") == "Kasun Silva" and th["with"].get("username", "").startswith("qalearner"), th.get("with"))
    r = requests.get(f"{P}/classroom/unread", headers=T)
    check("unread count for the teacher", r.status_code == 200 and r.json().get("messages", 0) >= 1, r.json() if r.status_code == 200 else r.status_code)
    r = requests.get(f"{P}/classroom/threads/{tid}", headers=T)
    msgs = r.json().get("messages", []) if r.status_code == 200 else []
    check("the conversation holds all 7 messages in order", len(msgs) == 7 and msgs[0]["body"] == "Hello teacher", len(msgs))
    mine_msg = next((m for m in msgs if m.get("mine")), None)
    r = requests.delete(f"{P}/classroom/threads/{tid}/messages/{mine_msg['id']}", headers=T)
    check("sender deletes their message for everyone", r.status_code == 200, r.status_code)
    other = next((m for m in msgs if not m.get("mine")), None)
    r = requests.delete(f"{P}/classroom/threads/{tid}/messages/{other['id']}", headers=T)
    check("nobody can delete the other person's message", r.status_code in (403, 404), r.status_code)
    r = requests.get(f"{P}/classroom/unread", headers=T)
    check("opening the conversation marks it read", r.status_code == 200 and r.json().get("messages") == 0, r.json())

    # --- review request (items 2, 3) ---
    sid = seed_session(learner)
    r = requests.post(f"{P}/classroom/reviews", headers=L, json={"session_id": sid, "class_code": code, "note": "Check Part 2"})
    rid = r.json().get("request", {}).get("id") if r.status_code in (200, 201) else None
    check("learner sends an assessment to the class teacher", bool(rid), r.text[:200])
    r = requests.post(f"{P}/classroom/reviews", headers=L, json={"session_id": sid, "class_code": "ZZZZZZ"})
    check("sending to a class the learner is not in is refused", r.status_code in (400, 403, 404), r.status_code)
    r = requests.get(f"{P}/classroom/reviews/{rid}", headers=T)
    rv = r.json() if r.status_code == 200 else {}
    parts = (rv.get("report") or {}).get("parts") or []
    check("teacher opens the full report of the shared session", len(parts) == 3, r.status_code)
    r = requests.post(f"{P}/classroom/reviews/{rid}/review", headers=T, json={
        "feedback": {"overall": "Good linking.", "strengths": "Fluent", "improve": "Past tense", "practice": "Retell a story"},
        "parts": [{"id": parts[1]["id"], "score": 66, "note": "Better than the AI thought"}, {"id": parts[0]["id"], "score": None, "note": ""}]})
    check("teacher sends the review", r.status_code == 200, r.text[:200])
    r = requests.get(f"{P}/classroom/reviews/{rid}", headers=L)
    rl = r.json().get("request", {}) if r.status_code == 200 else {}
    check("learner sees the teacher's full feedback (not only a label)", rl.get("status") == "reviewed"
          and rl.get("feedback", {}).get("improve") == "Past tense", rl.get("status"))
    r = requests.get(f"{BASE}/gw/api/learning/sessions/{sid}/report", headers=L)
    rep = r.json() if r.status_code == 200 else {}
    p2 = next((p for p in rep.get("parts", []) if p.get("part") == "part_2"), {})
    check("the report shows the teacher's score, the AI score and the note",
          (p2.get("review") or {}).get("ai_score") == 62 and (p2.get("review") or {}).get("by") == "Nimali Perera", p2.get("review") or r.status_code)

    # --- notifications (item 4) ---
    r = requests.get(f"{A}/notifications/summary", headers=L)
    s = r.json() if r.status_code == 200 else {}
    check("notification summary has unread items and a latest id", s.get("unread", 0) >= 1 and s.get("latest_id"), s)
    r = requests.get(f"{A}/notifications", headers=L, params={"since": s.get("latest_id")})
    check("polling with ?since= returns nothing new", r.status_code == 200 and r.json().get("items") is None, r.json() if r.status_code == 200 else r.status_code)
    requests.post(f"{A}/notifications/read", headers=L, json={"up_to": s.get("latest_id")})
    r = requests.get(f"{A}/notifications/summary", headers=L)
    check("opened notices stay read (not new again after signing in)", r.status_code == 200 and r.json().get("unread") == 0, r.json())

    # --- job suggestions (item 6) ---
    r = requests.get(f"{P}/jobs/fields", headers=L)
    f = r.json().get("fields", []) if r.status_code == 200 else []
    check("job categories are the English-intensive catalogue", len(f) == 13 and f[0]["name"] == "Software & IT", [x["name"] for x in f][:3])
    r = requests.get(f"{P}/jobs/recommendations", headers=L, params={"field": "business_analysis", "role": "business_analyst", "tier": "senior"})
    j = r.json() if r.status_code == 200 else {}
    ba = next((c for c in j.get("cards", []) if c["id"] == "business_analyst"), {})
    check("learner at B2 fits Business Analyst; Senior BA is the next step",
          j.get("level") == "B2" and ba.get("best") == "associate" and ba.get("next") in ("senior", "lead"),
          (j.get("level"), ba.get("best"), ba.get("next")) if r.status_code == 200 else (r.status_code, r.text[:300]))
    check("the goal shows what the senior tier needs", (j.get("target") or {}).get("tier", {}).get("level") == "C1", (j.get("target") or {}).get("tier"))
    check("the trained model is in use", (j.get("model") or {}).get("kind") == "model", j.get("model"))

    # --- leave class ---
    r = requests.post(f"{A}/leave-class", headers=L, json={"class_code": code})
    check("learner leaves the class", r.status_code == 200, r.status_code)
    r = requests.post(f"{P}/classroom/threads/{tid}/messages", headers=L, json={"body": "still here?"})
    check("after leaving, the learner cannot write in the class", r.status_code in (403, 404), r.status_code)
finally:
    with app.app_context():
        ids = ",".join(f"'{i}'" for i in created)
        if ids:
            for sql in (f"DELETE FROM class_messages WHERE thread_id IN (SELECT id FROM teacher_inquiries WHERE teacher_id IN ({ids}))",
                        f"DELETE FROM review_requests WHERE teacher_id IN ({ids}) OR learner_id IN ({ids})",
                        f"DELETE FROM teacher_inquiries WHERE teacher_id IN ({ids})",
                        f"DELETE FROM class_enrollments WHERE user_id IN ({ids})",
                        f"DELETE FROM classrooms WHERE teacher_id IN ({ids})",
                        f"DELETE FROM user_progress WHERE user_id IN ({ids})",
                        f"DELETE FROM level_events WHERE user_id IN ({ids})",
                        f"DELETE FROM user_roadmaps WHERE user_id IN ({ids})",
                        f"DELETE FROM notifications WHERE user_id IN ({ids})",
                        f"DELETE FROM admin_audit WHERE target_id IN ({ids}) OR actor_id IN ({ids})",
                        f"DELETE FROM usage_events WHERE user_id IN ({ids})",
                        f"DELETE FROM login_events WHERE user_id IN ({ids})",
                        f"DELETE FROM users WHERE id IN ({ids})"):
                try:
                    db.session.execute(db.text(sql))
                except Exception as e:  # noqa: BLE001
                    print("cleanup:", str(e)[:120])
            db.session.commit()
    passed = sum(ok for _, ok in results)
    print(f"\n{passed} of {len(results)} checks passed; temporary accounts removed")
