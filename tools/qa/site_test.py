"""End-to-end check of the December 2026 changes, through the gateway, with temporary accounts (@linguify.test,
which never receive mail) that are removed afterwards:
LinkedIn address and CV (upload, encrypted storage, replace, recruiter download, delete), teaching pathways,
the sign-up code check, recruiter approval and verification by the administrator, the public contact form,
pilot mode, currencies, message reports and the administrator's content-blind views.

usage (from "Linguify new", with the system running):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\qa\\site_test.py [http://127.0.0.1:8080]
"""
import datetime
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
P = f"{BASE}/gw/api/portal"
A = f"{BASE}/api/auth"
PDF = b"%PDF-1.4\n% Linguify QA CV " + TAG.encode() + b"\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n"
PDF2 = PDF.replace(b"QA CV", b"QA CV v2")


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""), flush=True)


def make_user(role, name, username, **extra):
    with app.app_context():
        u = User(email=f"qa-{username}-{TAG}@linguify.test", password_hash=generate_password_hash(uuid.uuid4().hex),
                 role=role, pathway="IELTS" if role == "Working Professional" else "CEFR", is_verified=True,
                 status=extra.pop("status", "active"), full_name=name, username=f"qa{username}{TAG}", **extra)
        db.session.add(u)
        db.session.commit()
        created.append(u.id)
        return u.id, {"Authorization": f"Bearer {_token_for(u)}"}


def sql(q, **params):
    with app.app_context():
        r = db.session.execute(db.text(q), params)
        rows = r.fetchall() if r.returns_rows else None
        db.session.commit()
        return rows


try:
    now = datetime.datetime.utcnow()
    learner, L = make_user("Working Professional", "Dilini Fernando", "pro", recruiter_visible=True)
    teacher, T = make_user("Teacher", "Nimali Perera", "teacher", org_name="University of Colombo",
                           org_verified_at=now)
    recruiter, R = make_user("Recruiter", "Ruwan Jayasinghe", "rec", status="pending",
                             org_name="QA Holdings (Pvt) Ltd", org_website="https://example.com",
                             org_registration="PV 00000", org_submitted_at=now)
    admin, AD = make_user("Admin", "QA Admin", "admin")

    # --- LinkedIn address (item 8) and teaching pathways (item 16)
    r = requests.put(f"{A}/profile", headers=L, json={"linkedin_url": "linkedin.com/in/dilini-qa/"})
    check("a LinkedIn address is saved in its standard form",
          r.status_code == 200 and r.json()["user"]["linkedin_url"] == "https://www.linkedin.com/in/dilini-qa", r.text[:200])
    r = requests.put(f"{A}/profile", headers=L, json={"linkedin_url": "https://example.com/me"})
    check("an address that is not a LinkedIn profile is refused", r.status_code == 400)
    r = requests.put(f"{A}/profile", headers=T, json={"teaching_pathways": "IELTS"})
    check("a teacher chooses the pathways they teach", r.status_code == 200 and r.json()["user"]["teaching_pathways"] == "IELTS")

    # --- sign-up code check (item 5): a wrong or missing code is explained, not silently refused
    r = requests.post(f"{A}/check-otp", json={"email": f"nobody-{TAG}@linguify.test", "otp": "12 34 56"})
    check("a code that was never sent is reported with a reason", r.status_code == 400 and r.json().get("code"), r.text[:200])

    # --- CV (items 8, 9): upload, encrypted at rest, replace, download
    r = requests.put(f"{P}/profile/cv", headers=L, files={"file": ("Dilini CV.pdf", PDF, "application/pdf")})
    check("the learner uploads a CV", r.status_code == 200 and r.json()["cv"]["filename"] == "Dilini CV.pdf", r.text[:200])
    r = requests.put(f"{P}/profile/cv", headers=L, files={"file": ("cv.pdf", b"MZ not a pdf", "application/pdf")})
    check("a file that is not a PDF or Word document is refused", r.status_code == 400)
    stored = sql("SELECT data, encrypted FROM learner_cvs WHERE user_id = :u", u=learner)
    check("the CV is stored encrypted", stored and stored[0][1] and PDF not in bytes(stored[0][0]))
    r = requests.put(f"{P}/profile/cv", headers=L, files={"file": ("Dilini CV 2026.pdf", PDF2, "application/pdf")})
    r2 = requests.get(f"{P}/profile/cv/file", headers=L)
    check("a new upload replaces the old CV", r.status_code == 200 and r2.content == PDF2
          and r.json()["cv"]["filename"] == "Dilini CV 2026.pdf")

    # --- recruiter approval (item 17): waiting, then approved and verified by the administrator
    r = requests.get(f"{A}/admin/users", headers=AD, params={"verification": "waiting", "q": TAG})
    check("the recruiter waits for verification in the admin list",
          r.status_code == 200 and any(u["id"] == recruiter for u in r.json()["users"]), r.text[:200])
    r = requests.get(f"{P}/admin/overview", headers=AD)
    check("the admin overview counts organizations to verify", (r.json()["users"] or {}).get("verification_waiting", 0) >= 1)
    r = requests.patch(f"{A}/admin/users/{recruiter}", headers=AD, json={"status": "active", "org_verified": True})
    check("the administrator approves and verifies the recruiter in one step", r.status_code == 200, r.text[:200])
    items = requests.get(f"{A}/notifications", headers=R).json().get("items") or []
    check("the recruiter is told the account is active and verified",
          any("verified" in str(n.get("title", "")).lower() for n in items), [n.get("title") for n in items][:3])

    r = requests.get(f"{A}/profile", headers=R)
    check("a recruiter has no teaching pathways", r.status_code == 200 and r.json()["user"].get("teaching_pathways") is None,
          (r.status_code, r.text[:300]))

    # --- the recruiter's candidate view: LinkedIn and the latest CV (item 8)
    r = requests.get(f"{P}/recruiter/candidate/{learner}/recommendations", headers=R)
    d = r.json() if r.status_code == 200 else {}
    check("the candidate view links the candidate's LinkedIn profile and latest CV",
          d.get("linkedin_url") == "https://www.linkedin.com/in/dilini-qa" and (d.get("cv") or {}).get("filename") == "Dilini CV 2026.pdf",
          r.status_code)
    r = requests.get(f"{P}/recruiter/candidate/{learner}/cv", headers=R)
    check("the recruiter downloads the latest CV", r.status_code == 200 and r.content == PDF2
          and "Dilini" in r.headers.get("Content-Disposition", ""), r.status_code)
    r = requests.get(f"{P}/recruiter/candidate/{learner}/cv", headers=T)
    check("a teacher cannot download a candidate CV", r.status_code in (403, 404))
    requests.delete(f"{P}/profile/cv", headers=L)
    r = requests.get(f"{P}/recruiter/candidate/{learner}/cv", headers=R)
    check("after the learner deletes the CV it can no longer be downloaded", r.status_code == 404)

    # --- pilot mode and currencies (items 11, 14)
    me = requests.get(f"{BASE}/api/billing/me", headers=L).json()
    check("pilot mode: the plan is shown and not enforced", me.get("pilot") is True and me.get("plan_code"), me)
    plans = requests.get(f"{BASE}/api/billing/plans").json()
    plus = next((p for p in plans.get("plans", []) if p.get("code") == "plus_monthly"), {})
    check("plans have prices in LKR and USD", "USD" in plans.get("currencies", []) and plus.get("price_usd"), plus)

    # --- public address (item 6)
    r = requests.get(f"{P}/site/config")
    check("the site reports whether its address is public", r.status_code == 200 and "public" in r.json())

    # --- contact page (item 3)
    r = requests.post(f"{P}/site/contact", json={"name": "QA Visitor", "email": f"visitor-{TAG}@linguify.test",
                                                 "topic": "schools", "message": "We would like a pilot for our school."})
    check("a visitor sends a message from the contact page", r.status_code == 201, r.text[:200])
    requests.post(f"{P}/site/contact", json={"name": "Bot", "email": f"bot-{TAG}@linguify.test", "website": "http://spam",
                                             "message": "Buy now buy now buy now"})
    rows = requests.get(f"{P}/admin/contact", headers=AD).json().get("messages", [])
    mine = [m for m in rows if TAG in m["email"]]
    check("the administrator reads it; the robot's message was dropped",
          len(mine) == 1 and mine[0]["message"].startswith("We would like"), [m["email"] for m in mine])
    if mine:
        r = requests.post(f"{P}/admin/contact/{mine[0]['id']}", headers=AD, json={"status": "answered"})
        check("the administrator marks it answered", r.status_code == 200 and r.json()["message"]["status"] == "answered")

    # --- conversations: private to the participants; a reported message is the only thing the admin can open
    code = requests.post(f"{P}/teacher/classrooms", headers=T, json={"class_name": "QA Site", "description": "t"}).json()["classroom"]["class_code"]
    requests.post(f"{A}/join-class", headers=L, json={"class_code": code})
    tid = requests.post(f"{P}/classroom/threads", headers=L, json={"class_code": code, "subject": "Help",
                                                                  "body": "Hello teacher"}).json()["thread"]["id"]
    m = requests.post(f"{P}/classroom/threads/{tid}/messages", headers=T, json={"body": f"Private reply {TAG}"}).json()
    mid = (m.get("message") or {}).get("id")
    msgs = requests.get(f"{P}/admin/messages", headers=AD).json()
    check("the admin message list has no message text", msgs.get("private") is True and "Private reply" not in str(msgs)
          and "Hello teacher" not in str(msgs))
    own = next((x["id"] for x in requests.get(f"{P}/classroom/threads/{tid}", headers=L).json()["messages"] if x.get("mine")), None)
    check("a participant cannot report their own message",
          requests.post(f"{P}/classroom/threads/{tid}/messages/{own}/report", headers=L, json={"reason": "spam"}).status_code == 400)
    r = requests.post(f"{P}/classroom/threads/{tid}/messages/{mid}/report", headers=L, json={"reason": "inappropriate", "detail": "QA"})
    check("the learner reports the teacher's message", r.status_code == 201, r.text[:200])
    reps = requests.get(f"{P}/admin/message-reports", headers=AD).json().get("reports", [])
    rep = next((x for x in reps if x["message_id"] == mid), None)
    check("the report reaches the administrator without the message text", rep and "Private reply" not in str(rep), rep)
    r = requests.get(f"{P}/admin/message-reports/{rep['id']}/message", headers=AD) if rep else None
    check("the administrator opens only the reported message", r is not None and r.status_code == 200
          and r.json()["message"]["body"] == f"Private reply {TAG}")
    audit = requests.get(f"{A}/admin/audit", headers=AD, params={"target_id": teacher}).json().get("entries", [])
    check("opening a reported message is written to the activity log",
          "open_reported_message" in [e["action"] for e in audit], [e["action"] for e in audit][:5])
    r = requests.post(f"{P}/admin/message-reports/{rep['id']}", headers=AD, json={"status": "dismissed"}) if rep else None
    check("the administrator resolves the report", r is not None and r.status_code == 200)
    body = sql("SELECT body FROM class_messages WHERE id = :m", m=mid)
    check("message text is encrypted in the database", body and str(body[0][0]).startswith("enc1:"))

    # --- the admin's view of a learner: activity only (item 15)
    d = requests.get(f"{P}/admin/users/{learner}/detail", headers=AD).json()
    check("the admin user page shows activity only", (d.get("learning") or {}).get("private") is True
          and "criteria" not in str(d.get("learning")))
finally:
    with app.app_context():
        ids = ",".join(f"'{i}'" for i in created)
        if ids:
            for q in (f"DELETE FROM message_reports WHERE reporter_id IN ({ids}) OR reported_id IN ({ids})",
                      f"DELETE FROM class_messages WHERE thread_id IN (SELECT id FROM teacher_inquiries WHERE teacher_id IN ({ids}))",
                      f"DELETE FROM teacher_inquiries WHERE teacher_id IN ({ids})",
                      f"DELETE FROM class_enrollments WHERE user_id IN ({ids})",
                      f"DELETE FROM classrooms WHERE teacher_id IN ({ids})",
                      f"DELETE FROM learner_cvs WHERE user_id IN ({ids})",
                      f"DELETE FROM contact_messages WHERE email LIKE '%-{TAG}@linguify.test'",
                      f"DELETE FROM notifications WHERE user_id IN ({ids})",
                      f"DELETE FROM admin_audit WHERE target_id IN ({ids}) OR actor_id IN ({ids})",
                      f"DELETE FROM usage_events WHERE user_id IN ({ids})",
                      f"DELETE FROM login_events WHERE user_id IN ({ids})",
                      f"DELETE FROM users WHERE id IN ({ids})"):
                try:
                    db.session.execute(db.text(q))
                except Exception as e:  # noqa: BLE001
                    print("cleanup:", str(e)[:120])
            db.session.commit()
    passed = sum(ok for _, ok in results)
    print(f"\n{passed} of {len(results)} checks passed; temporary accounts removed")
