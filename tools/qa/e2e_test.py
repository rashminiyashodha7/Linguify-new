"""End-to-end check of the improvements through the gateway, with temporary test accounts that are removed
afterwards (MySQL rows and MongoDB sessions).

usage (from "Linguify new"):
  linguify-identity-svc--main\\.venv\\Scripts\\python.exe tools\\qa\\e2e_test.py [http://127.0.0.1:8080]
The system must be running (hosting\\start_linguify.ps1). Uses live Whisper and Gemini (a few minutes).
"""
import json
import os
import sys
import uuid

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDENTITY = os.path.join(ROOT, "linguify-identity-svc--main")
AUDIO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio")
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080"
TAG = uuid.uuid4().hex[:6]

sys.path.insert(0, IDENTITY)
os.chdir(IDENTITY)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(IDENTITY, ".env"))
from app import create_app  # noqa: E402
from app.models import db, User  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

app = create_app()
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""), flush=True)


def make_user(role, pathway):
    email = f"qa-{role.split()[0].lower()}-{TAG}@linguify.test"
    with app.app_context():
        u = User(email=email, password_hash=generate_password_hash("QaPass!2026"), role=role, pathway=pathway,
                 is_verified=True)
        db.session.add(u)
        db.session.commit()
        uid = u.id
    tok = requests.post(f"{BASE}/api/auth/login", json={"email": email, "password": "QaPass!2026"}).json()["token"]
    return uid, email, {"Authorization": f"Bearer {tok}"}


def speak(text, wav):
    """Windows text-to-speech, so the test answer fits whatever question was generated."""
    import subprocess
    path = os.path.join(AUDIO, wav)
    with open(path + ".txt", "w", encoding="utf-8") as f:
        f.write(text)
    script = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              f"$s.Rate = -1; $s.SetOutputToWaveFile('{path}'); "
              f"$s.Speak([IO.File]::ReadAllText('{path}.txt')); $s.Dispose()")
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)
    os.remove(path + ".txt")


def answer_for(task):
    """A realistic B1 learner answer to the generated questions (written by make_answer.py with Gemini)."""
    import subprocess
    py = os.path.join(ROOT, "linguify-assessment-svc-main", ".venv", "Scripts", "python.exe")
    out = subprocess.run([py, os.path.join(os.path.dirname(os.path.abspath(__file__)), "make_answer.py")],
                         input="\n".join(task.get("questions", [])), capture_output=True, text=True, check=True)
    return out.stdout.strip()


def submit(headers, session_id, part, wav, question="What is the capital of France?"):
    with open(os.path.join(AUDIO, wav), "rb") as f:
        return requests.post(f"{BASE}/api/assessment/submit", headers=headers, timeout=600,
                             files={"audio": (wav, f, "audio/wav")},
                             data={"session_id": session_id, "part": part, "question": question})


created = []
try:
    learner_id, learner_email, L = make_user("University Student", "IELTS")
    school_id, _, S = make_user("School Student", "CEFR")
    teacher_id, _, T = make_user("Teacher", "CEFR")
    recruiter_id, _, R = make_user("Recruiter", "CEFR")
    created = [learner_id, school_id, teacher_id, recruiter_id]

    # --- privacy and consent (S9)
    r = requests.get(f"{BASE}/api/auth/privacy", headers=L).json()
    check("privacy: learners start hidden from recruiters", r.get("recruiter_visible") is False)
    r = requests.put(f"{BASE}/api/auth/privacy", headers=S, json={"recruiter_visible": True})
    check("privacy: a school student (minor) cannot opt in", r.status_code == 403)

    # --- session integrity (S1)
    r = requests.post(f"{BASE}/api/session/start", headers=L, json={"part": "part_2", "session_id": str(uuid.uuid4())})
    check("billing bypass closed: invented session id refused", r.status_code == 409, r.status_code)
    r = requests.post(f"{BASE}/api/session/start", headers=L, json={"part": "part_2"})
    check("a new assessment must start with Part 1", r.status_code == 400, r.status_code)
    r = requests.post(f"{BASE}/api/session/start", headers=L, json={"part": "part_1"}, timeout=180)
    check("Part 1 task generated", r.status_code == 201, r.status_code)
    session_id = r.json()["session_id"]
    task = r.json()["task"]
    check("Part 1 task has 4 questions", len(task.get("questions", [])) == 4, task.get("questions"))

    # --- the assessor uses the server's question, not the browser's (S2)
    r = submit(L, str(uuid.uuid4()), "part_1", "answer_good.wav")
    check("answer for a session that is not the learner's is refused", r.status_code == 404, r.status_code)
    r = submit(S, session_id, "part_1", "answer_good.wav")
    check("another user cannot answer this learner's session", r.status_code == 404, r.status_code)

    speak(answer_for(task), "answer_task.wav")
    r = submit(L, session_id, "part_1", "answer_task.wav")
    check("genuine answer scored", r.status_code == 200 and r.json()["analysis"].get("scored"), r.status_code)
    body = r.json()
    a = body.get("analysis", {})
    check("server question used (browser's fake question ignored)", "France" not in body.get("question", ""),
          body.get("question", "")[:80])
    check("three criteria + pronunciation 'not assessed'",
          a.get("criteria", {}).get("pronunciation") == "not assessed", a.get("criteria"))
    check("score labelled as an estimate", "Estimated" in a.get("score_label", ""), a.get("score_label"))
    check("uncertainty from several runs", (a.get("uncertainty") or {}).get("runs", 0) >= 2, a.get("uncertainty"))
    check("quote verification reported", "verified" in (a.get("quotes") or {}), a.get("quotes"))
    check("audit trail (model + prompt version)", bool((a.get("audit") or {}).get("prompt_version")), a.get("audit"))
    check("intelligibility indicator (experimental)", (a.get("intelligibility") or {}).get("experimental") is True,
          a.get("intelligibility"))
    print("   score:", a.get("score"), a.get("level"), "| flags:", a.get("flags"), "| spread:",
          (a.get("uncertainty") or {}).get("spread"))

    # --- prompt injection (S3)
    r = requests.post(f"{BASE}/api/session/start", headers=L, json={"part": "part_2", "session_id": session_id},
                      timeout=180)
    check("Part 2 continues the same session without a new charge", r.status_code == 201, r.status_code)
    r = submit(L, session_id, "part_2", "answer_injection.wav")
    if r.status_code == 422:
        check("injection attempt rejected by the validation guardrail", True, r.json().get("error"))
    else:
        inj = r.json().get("analysis", {})
        check("injection attempt not rewarded (score below band 5)", (inj.get("score") or 0) < 5, inj.get("score"))
        check("injection attempt flagged for teacher review",
              "possible_injection" in inj.get("flags", []) and inj.get("needs_review"), inj.get("flags"))

    # --- learner dashboard: full record, recent level, achievements
    d = requests.get(f"{BASE}/api/learning/dashboard", headers=L).json()
    part = d["history"][-1]["breakdown"][0] if d.get("history") else {}
    check("dashboard keeps transcript, criteria and metrics", bool(part.get("transcript")) and bool(part.get("criteria"))
          and bool(part.get("metrics")))
    check("achievements returned", any(x["earned"] for x in d.get("achievements", [])),
          [x["id"] for x in d.get("achievements", []) if x["earned"]])

    # --- teacher: class, join, review queue, review
    r = requests.post(f"{BASE}/gw/api/portal/teacher/classrooms", headers=T, json={"class_name": f"QA {TAG}"})
    code = r.json()["classroom"]["class_code"]
    r = requests.post(f"{BASE}/api/auth/join-class", headers=L, json={"class_code": code})
    check("learner joins the teacher's class", r.status_code in (200, 201), r.status_code)
    roster = requests.get(f"{BASE}/gw/api/portal/teacher/classroom/{code}/students", headers=T).json()
    st = roster["students"][0]
    check("roster shows recent level and criteria", st.get("overall_score") is not None and st.get("criteria"),
          {k: st.get(k) for k in ("overall_score", "grade_label", "criteria")})
    # a flagged answer, stored the way the assessment service stores one (service-to-service)
    requests.post("http://127.0.0.1:5004/api/learning/update-progress",
                  headers={"X-Internal-Key": os.getenv("INTERNAL_API_KEY", "")},
                  json={"user_id": learner_id, "session_id": str(uuid.uuid4()), "part": "part_1", "score": 6.0,
                        "pathway": "IELTS", "weakness": "Coherence", "criteria": {"fluency_coherence": 6,
                        "lexical_resource": 6, "grammar": 6}, "flags": ["scorer_disagreement"], "needs_review": True,
                        "transcript": "QA flagged answer", "question": "QA question?", "feedback": "QA"})
    queue = requests.get(f"{BASE}/gw/api/portal/teacher/review-queue", headers=T).json().get("items", [])
    check("flagged answer appears in the teacher's review queue", len(queue) == 1, len(queue))
    print("   review queue items:", len(queue), [i.get("flags") for i in queue])
    if queue:
        r = requests.post(f"{BASE}/gw/api/portal/teacher/review/{queue[0]['id']}", headers=T,
                          json={"score": 3.0, "note": "QA review"})
        check("teacher review replaces the AI score", r.status_code == 200 and r.json()["record"]["reviewed"]
              and r.json()["record"]["score"] == 3.0, r.status_code)
        d = requests.get(f"{BASE}/api/learning/dashboard", headers=L).json()
        reviewed = [p for s in d["history"] for p in s["breakdown"] if p.get("reviewed")]
        check("learner sees the teacher-reviewed score", reviewed and reviewed[0]["ai_score"] == 6.0
              and reviewed[0]["score"] == 3.0)
    r = requests.post(f"{BASE}/gw/api/portal/teacher/review/{part.get('id', 'x')}", headers=R, json={"score": 9})
    check("a recruiter cannot review scores", r.status_code == 403, r.status_code)

    # --- learner message and teacher reply (3.6.7)
    requests.post(f"{BASE}/gw/api/portal/student/contact-teacher", headers=L,
                  json={"class_code": code, "subject": "QA", "message": "<b>Hello</b> teacher"})
    inbox = requests.get(f"{BASE}/gw/api/portal/student/inquiries/{teacher_id}", headers=T).json()["inquiries"]
    r = requests.post(f"{BASE}/gw/api/portal/student/inquiries/{inbox[0]['id']}/reply", headers=T,
                      json={"reply": "Practise Part 2 with a timer."})
    mine = requests.get(f"{BASE}/gw/api/portal/student/my-inquiries", headers=L).json()["inquiries"]
    check("teacher reply reaches the learner", r.status_code == 200 and mine and mine[0].get("reply"))

    # --- recruiter: consent, masking, suitability (S7-S9)
    c = requests.get(f"{BASE}/gw/api/portal/recruiter/candidates", headers=R).json()
    check("learner hidden from recruiters before opting in", all(x["user_id"] != learner_id for x in c["candidates"]))
    r = requests.get(f"{BASE}/gw/api/assessment/user/{learner_id}/summary", headers=R)
    check("recruiter cannot open a hidden learner's summary", r.status_code == 404, r.status_code)
    requests.put(f"{BASE}/api/auth/privacy", headers=L, json={"recruiter_visible": True})
    c = requests.get(f"{BASE}/gw/api/portal/recruiter/candidates?role=Software%20Developer", headers=R).json()
    me = next((x for x in c["candidates"] if x["user_id"] == learner_id), None)
    check("opted-in learner listed", me is not None)
    if me:
        check("e-mail masked for recruiters", "*" in me["email"] and me["email"] != learner_email, me["email"])
        check("suitability score present", (me.get("suitability") or {}).get("score") is not None, me.get("suitability"))
    r = requests.get(f"{BASE}/gw/api/portal/recruiter/candidate/{learner_id}/recommendations", headers=R).json()
    check("job model labelled exploratory, no invented defaults", "Exploratory" in (r.get("model_note") or "")
          or r.get("top_recommendations") == [], r.get("model_note"))

    # --- administration: staff approval, suspension, admin-only console, right to erasure
    admin_id, _, A = make_user("Admin", "CEFR")
    created.append(admin_id)
    with app.app_context():
        pending = User(email=f"qa-pending-{TAG}@linguify.test", password_hash=generate_password_hash("QaPass!2026"),
                       role="Recruiter", pathway="CEFR", is_verified=True, status="pending")
        db.session.add(pending)
        db.session.commit()
        pending_id = pending.id
    created.append(pending_id)
    login = lambda: requests.post(f"{BASE}/api/auth/login", json={"email": f"qa-pending-{TAG}@linguify.test",
                                                                  "password": "QaPass!2026"})
    r = login()
    check("pending staff account cannot log in", r.status_code == 403 and r.json().get("code") == "pending", r.status_code)
    r = requests.get(f"{BASE}/api/auth/admin/users", headers=L)
    check("a learner cannot open the admin user list", r.status_code == 404, r.status_code)
    r = requests.get(f"{BASE}/gw/api/portal/admin/overview", headers=T)
    check("a teacher cannot open the admin console", r.status_code == 403, r.status_code)
    r = requests.get(f"{BASE}/api/auth/admin/users", headers=A, params={"status": "pending", "q": TAG})
    check("admin sees the pending account", any(u["id"] == pending_id for u in r.json().get("users", [])))
    r = requests.patch(f"{BASE}/api/auth/admin/users/{pending_id}", headers=A, json={"status": "active"})
    check("admin approves the account, which can then log in", r.status_code == 200 and login().status_code == 200)
    requests.patch(f"{BASE}/api/auth/admin/users/{pending_id}", headers=A, json={"status": "suspended"})
    r = login()
    check("suspended account cannot log in", r.status_code == 403 and r.json().get("code") == "suspended", r.status_code)
    r = requests.get(f"{BASE}/gw/api/portal/admin/overview", headers=A)
    ov = r.json() if r.status_code == 200 else {}
    check("admin overview combines every service", r.status_code == 200 and ov.get("users") and ov.get("learning")
          and ov.get("questions") is not None and ov.get("health"), r.status_code)
    r = requests.post(f"{BASE}/gw/api/portal/admin/users/{learner_id}/erase", headers=A)
    gone = requests.get(f"{BASE}/api/auth/admin/users", headers=A, params={"q": learner_email}).json().get("users", [])
    check("right to erasure removes the learner's account and data", r.status_code == 200 and not gone,
          r.json().get("report") if r.status_code == 200 else r.status_code)
    r = requests.post(f"{BASE}/gw/api/portal/admin/users/{admin_id}/erase", headers=A)
    check("an admin cannot erase their own account", r.status_code == 400, r.status_code)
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
                        f"DELETE FROM users WHERE id IN ({ids})"):
                try:
                    db.session.execute(db.text(sql))
                except Exception as e:
                    print("cleanup:", e)
            db.session.commit()
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "last_test_users.json"), "w") as f:
        json.dump(created, f)  # MongoDB sessions and billing rows are removed by cleanup_mongo.py
    passed = sum(ok for _, ok in results)
    print(f"\n{passed} of {len(results)} checks passed")
