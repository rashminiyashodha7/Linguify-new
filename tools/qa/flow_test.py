"""End-to-end check of the December 2026 workflow fixes, through the gateway, with temporary accounts
(@linguify.test, which never receive mail) that are removed afterwards:
- the administrator answers a contact message by e-mail (system mailbox);
- recruiters choose requirements from the same job catalogue learners see, and the reference level is the tier's;
- the recruiter's pool has job categories and each candidate's suggested roles, the same as the learner's own list;
- the candidate view shows the candidate's goal and follows the chosen category;
- a completed screening task tells the learner it was submitted and tells the recruiter; the recruiter's
  matched / not matched decision is sent to the learner.

usage (from "Linguify new", with the system running):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\qa\\flow_test.py [http://127.0.0.1:8080]
"""
import json
import os
import sys
import uuid
from datetime import datetime, timedelta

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


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail not in ("", None) else ""), flush=True)


def make_user(role, name, username, **extra):
    with app.app_context():
        u = User(email=f"qa-{username}-{TAG}@linguify.test", password_hash=generate_password_hash(uuid.uuid4().hex),
                 role=role, pathway="IELTS", is_verified=True, status="active", full_name=name,
                 username=f"qa{username}{TAG}", **extra)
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


def add_session(uid, scores, days_ago=1):
    sid = str(uuid.uuid4())
    when = datetime.utcnow() - timedelta(days=days_ago)
    for i, sc in enumerate(scores, 1):
        sql("INSERT INTO user_progress (id, user_id, session_id, part, score, pathway, weakness, timestamp, criteria, "
            "audit, needs_review, transcript, question, feedback) VALUES (:id, :u, :s, :p, :sc, 'IELTS', 'Linking', :t, "
            ":c, :a, 0, 'QA answer', 'QA question?', 'QA')",
            id=str(uuid.uuid4()), u=uid, s=sid, p=f"part_{i}", sc=sc, t=when + timedelta(minutes=5 * i),
            c=json.dumps({"fluency_coherence": sc, "lexical_resource": sc, "grammar": sc}),
            a=json.dumps({"track": "general"}))
    return sid


def notices(headers):
    return [n.get("title", "") for n in (requests.get(f"{A}/notifications", headers=headers).json().get("items") or [])]


try:
    now = datetime.utcnow()
    learner, L = make_user("Working Professional", "Dilini Fernando", "pro", recruiter_visible=True,
                           job_field="software_it", career_role=None)
    recruiter, R = make_user("Recruiter", "Ruwan Jayasinghe", "rec", org_name="QA Holdings (Pvt) Ltd",
                             org_website="https://example.com", org_submitted_at=now, org_verified_at=now)
    admin, AD = make_user("Admin", "QA Admin", "admin")
    add_session(learner, [6.5, 6.5, 7.0], days_ago=3)
    add_session(learner, [7.0, 6.5, 7.0], days_ago=1)

    # --- contact reply by system mail
    requests.post(f"{P}/site/contact", json={"name": "QA Visitor", "email": f"visitor-{TAG}@linguify.test",
                                             "topic": "general", "message": "How do school pilots work?"})
    msg = next((m for m in requests.get(f"{P}/admin/contact", headers=AD).json().get("messages", [])
                if m["email"] == f"visitor-{TAG}@linguify.test"), None)
    r = requests.post(f"{P}/admin/contact/{msg['id']}/reply", headers=AD, json={"message": "Thank you.\nHere is how."}) \
        if msg else None
    check("the administrator replies to a contact message by e-mail",
          r is not None and r.status_code == 200 and r.json()["message"]["status"] == "answered"
          and r.json()["message"]["reply"].startswith("Thank you"), r.text[:200] if r is not None else "no message")
    check("an empty reply is refused", msg and requests.post(f"{P}/admin/contact/{msg['id']}/reply", headers=AD,
                                                             json={"message": " "}).status_code == 400)

    # --- the job catalogue is shared by learners and recruiters
    cat = requests.get(f"{P}/jobs/catalogue", headers=R).json()
    role = next(r for r in cat["roles"] if r["category"] == "software_it")
    tier = role["tiers"][2]
    d = requests.get(f"{P}/recruiter/descriptors", headers=R, params={"role_id": role["id"], "tier": tier["id"]}).json()
    check("the reference level is the catalogue tier's level",
          d["recommendation"]["source"] == "catalogue" and d["recommendation"]["level"] == tier["level"], d["recommendation"])
    r = requests.post(f"{P}/recruiter/requirements", headers=R, json={
        "catalogue_role": role["id"], "catalogue_tier": tier["id"], "scale_levels": {"interview": tier["level"]}})
    req = r.json().get("requirement", {})
    check("a requirement is saved from the catalogue", r.status_code == 201 and req.get("catalogue_role") == role["id"]
          and req.get("role_title") == tier["title"] and req.get("catalogue_category") == "software_it", r.text[:300])
    check("a role that is not in the catalogue is refused",
          requests.post(f"{P}/recruiter/requirements", headers=R, json={
              "catalogue_role": "nope", "catalogue_tier": "x", "scale_levels": {"interview": "B2"}}).status_code == 400)

    # --- pool: categories and the same suggested roles the learner sees
    pool = requests.get(f"{P}/recruiter/pool", headers=R, params={"category": "software_it"}).json()
    item = next((i for i in pool.get("items", []) if i["candidate_id"] == learner), None)
    mine = requests.get(f"{P}/jobs/recommendations", headers=L, params={"field": "software_it"}).json()
    learner_top = [c["id"] for c in mine.get("cards", [])[:3]]
    check("the pool lists job categories", len(pool.get("categories", [])) >= 10, len(pool.get("categories", [])))
    check("the pool shows the candidate's suggested roles in that category",
          item and item["roles"] and all(x["category"] == "software_it" for x in item["roles"]), item and item["roles"][:1])
    check("the recruiter sees the same roles, in the same order, as the learner",
          item and [x["role_id"] for x in item["roles"]] == learner_top, (item and [x["role_id"] for x in item["roles"]], learner_top))

    # --- candidate view follows the category and shows the learner's own goal
    sql("UPDATE users SET career_role = :r, career_tier = :t WHERE id = :u", r=role["id"], t=tier["id"], u=learner)
    cv = requests.get(f"{P}/recruiter/candidate/{learner}/recommendations", headers=R).json()
    check("the candidate view uses the category the learner follows", cv.get("role_category_id") == "software_it"
          and cv.get("candidate_category"), (cv.get("role_category_id"), cv.get("candidate_category")))
    check("the candidate view shows the learner's goal", (cv.get("candidate_goal") or {}).get("role_id") == role["id"],
          cv.get("candidate_goal"))

    # --- screening: submitted notices and the recruiter's decision
    r = requests.post(f"{P}/recruiter/screenings", headers=R, json={"candidate_id": learner, "role_title": tier["title"],
                                                                   "required_level": tier["level"]})
    inv = (r.json().get("invite") or {}).get("id")
    check("the recruiter sends a screening task", r.status_code == 201, r.text[:200])
    result = {"complete": True, "level": "B2", "score": 6.8, "parts": [], "competencies": []}
    sql("UPDATE screening_invites SET status = 'completed', completed_at = UTC_TIMESTAMP(), result = :r WHERE id = :i",
        r=json.dumps(result), i=inv)
    requests.get(f"{P}/student/screenings", headers=L)  # the learner's list notices the completion
    import time
    time.sleep(3)  # notices are sent in the background
    check("the learner is told the task was submitted",
          any("was submitted" in t for t in notices(L)), notices(L)[:3])
    check("the recruiter is told the task was completed",
          any("completed the screening task" in t for t in notices(R)), notices(R)[:3])
    flag = sql("SELECT completion_notified FROM screening_invites WHERE id = :i", i=inv)
    check("the completion is announced only once", flag and flag[0][0])
    r = requests.post(f"{P}/recruiter/screenings/{inv}/decision", headers=R, json={"decision": "matched",
                                                                                 "note": "We will call you."})
    check("the recruiter records that the profile matches", r.status_code == 200 and r.json()["invite"]["decision"] == "matched")
    time.sleep(3)
    check("the learner is told the decision", any("matches" in t for t in notices(L)), notices(L)[:3])
    mine = requests.get(f"{P}/student/screenings", headers=L).json()["screenings"]
    check("the learner sees the decision and the note", mine and mine[0]["decision"] == "matched"
          and mine[0]["decision_note"] == "We will call you.")
    check("a decision needs a completed task", requests.post(f"{P}/recruiter/screenings/{inv}/decision", headers=R,
                                                             json={"decision": "maybe"}).status_code == 400)
finally:
    with app.app_context():
        ids = ",".join(f"'{i}'" for i in created)
        if ids:
            for q in (f"DELETE FROM screening_invites WHERE recruiter_id IN ({ids}) OR candidate_id IN ({ids})",
                      f"DELETE FROM job_role_requirements WHERE recruiter_id IN ({ids})",
                      f"DELETE FROM contact_messages WHERE email LIKE '%-{TAG}@linguify.test'",
                      f"DELETE FROM user_progress WHERE user_id IN ({ids})",
                      f"DELETE FROM user_roadmaps WHERE user_id IN ({ids})",
                      f"DELETE FROM level_events WHERE user_id IN ({ids})",
                      f"DELETE FROM notifications WHERE user_id IN ({ids})",
                      f"DELETE FROM usage_events WHERE user_id IN ({ids})",
                      f"DELETE FROM admin_audit WHERE target_id IN ({ids}) OR actor_id IN ({ids})",
                      f"DELETE FROM login_events WHERE user_id IN ({ids})",
                      f"DELETE FROM users WHERE id IN ({ids})"):
                try:
                    db.session.execute(db.text(q))
                except Exception as e:  # noqa: BLE001
                    print("cleanup:", str(e)[:120])
            db.session.commit()
    passed = sum(ok for _, ok in results)
    print(f"\n{passed} of {len(results)} checks passed; temporary accounts removed")
