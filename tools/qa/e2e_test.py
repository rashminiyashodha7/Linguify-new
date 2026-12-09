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
    with app.app_context():  # discovery and contact need a verified organisation (tested in recruiter_flow_test.py)
        from datetime import datetime as _dt
        rec = User.query.get(recruiter_id)
        rec.org_name, rec.org_website, rec.org_registration = f"QA Org {TAG}", "https://qa.test", "PV 1"
        rec.org_verified_at = _dt.utcnow()
        db.session.commit()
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
    check("first assessment: mixed-level placement staircase (A2, B1, B2, C1)",
          task.get("placement") is True and task.get("question_levels") == ["A2", "B1", "B2", "C1"],
          task.get("question_levels"))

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
    # pronunciation is estimated from the audio and shown beside the three criteria (or "not assessed");
    # it joins the overall score only with PRONUNCIATION_IN_OVERALL=on
    p = a.get("criteria", {}).get("pronunciation")
    check("three criteria + pronunciation estimate or 'not assessed'",
          p == "not assessed" or isinstance(p, (int, float)), a.get("criteria"))
    check("score labelled with its scale", "scale" in a.get("score_label", ""), a.get("score_label"))
    check("uncertainty from several runs", (a.get("uncertainty") or {}).get("runs", 0) >= 2, a.get("uncertainty"))
    check("quote verification reported", "verified" in (a.get("quotes") or {}), a.get("quotes"))
    check("audit trail (model + prompt version)", bool((a.get("audit") or {}).get("prompt_version")), a.get("audit"))
    check("intelligibility indicator (experimental)", (a.get("intelligibility") or {}).get("experimental") is True,
          a.get("intelligibility"))
    print("   score:", a.get("score"), a.get("level"), "| flags:", a.get("flags"), "| spread:",
          (a.get("uncertainty") or {}).get("spread"))
    co = a.get("coaching") or {}
    said = body.get("transcript", "")
    check("coaching: model answer, vocabulary and delivery profile returned",
          bool(co.get("model_answer")) and len(co.get("vocabulary", [])) >= 1 and len(co.get("delivery", [])) == 5,
          {k: (len(v) if isinstance(v, (list, str)) else v) for k, v in co.items() if k in ("model_answer", "vocabulary", "delivery")})
    check("coaching: every correction quotes the learner's own words",
          all(said[c["start"]:c["end"]] == c["original"] for c in co.get("corrections", [])),
          [c["original"] for c in co.get("corrections", [])])
    check("coaching: display segments rebuild the transcript", "".join(x["text"] for x in co.get("segments", [])) == said)
    check("audit records the level decision (placement)",
          ((a.get("audit") or {}).get("level_policy") or {}).get("mode") == "placement", (a.get("audit") or {}).get("level_policy"))

    # --- prompt injection (S3)
    r = requests.post(f"{BASE}/api/session/start", headers=L, json={"part": "part_2", "session_id": session_id},
                      timeout=180)
    check("Part 2 continues the same session without a new charge", r.status_code == 201, r.status_code)
    lp2 = r.json().get("task", {}).get("level_policy") or {}
    check("placement: Part 2 aimed at the level Part 1 showed", lp2.get("mode") == "placement" and
          "Part 1 showed" in lp2.get("reason", ""), lp2)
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
    last = (d.get("history") or [{}])[-1]
    check("dashboard: every session with day number, scores only (answers in the session report)",
          last.get("day") == 1 and last.get("detail_available") is True and "breakdown" not in last
          and (d.get("tracks") or {}).get("general", {}).get("sessions") == len(d.get("history", [])),
          {k: last.get(k) for k in ("n", "day", "score", "level")})
    rep = requests.get(f"{BASE}/api/learning/sessions/{last.get('session_id')}/report", headers=L).json()
    part = (rep.get("parts") or [{}])[0]
    check("session report keeps transcript, criteria and metrics", bool(part.get("transcript")) and bool(part.get("criteria"))
          and bool(part.get("metrics")))
    check("achievements returned", any(x["earned"] for x in d.get("achievements", [])),
          [x["id"] for x in d.get("achievements", []) if x["earned"]])
    check("session report keeps the coaching record", bool((part.get("coaching") or {}).get("model_answer")))
    r = requests.get(f"{BASE}/api/learning/sessions/{last.get('session_id')}/report.pdf", headers=L)
    check("session report downloads as a PDF", r.status_code == 200 and r.content[:5] == b"%PDF-", r.status_code)
    r = requests.get(f"{BASE}/api/learning/report.pdf", headers=L)
    check("full progress report downloads as a PDF", r.status_code == 200 and r.content[:5] == b"%PDF-", r.status_code)
    r = requests.get(f"{BASE}/api/learning/sessions/{last.get('session_id')}/report", headers=R)
    check("another user cannot open the learner's session report", r.status_code == 404, r.status_code)
    lvl = requests.get(f"{BASE}/api/learning/level-path", headers=L).json()
    check("level path: placement level, working level and next targets",
          lvl.get("status") == "active" and lvl.get("working_level") and set((lvl.get("next") or {}).get("targets", {}))
          == {"part_1", "part_2", "part_3"}, {k: lvl.get(k) for k in ("status", "working_level", "trend")})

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
        reviewed = [p for s in d["history"] if s.get("reviewed")
                    for p in requests.get(f"{BASE}/api/learning/sessions/{s['session_id']}/report", headers=L)
                    .json().get("parts", []) if p.get("reviewed")]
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
    r = requests.get(f"{BASE}/gw/api/portal/recruiter/candidate/{learner_id}/history", headers=R)
    check("recruiter cannot open a hidden learner's history", r.status_code == 404, r.status_code)
    requests.put(f"{BASE}/api/auth/privacy", headers=L, json={"recruiter_visible": True})
    pv = requests.get(f"{BASE}/api/auth/privacy", headers=L).json()
    check("privacy: answers not shared with recruiters by default", pv.get("recruiter_visible") is True
          and pv.get("share_sessions") is False, pv)
    ch = requests.get(f"{BASE}/gw/api/portal/recruiter/candidate/{learner_id}/history", headers=R).json()
    rows = ((ch.get("tracks") or {}).get("general") or {}).get("history", [])
    check("recruiter: every session's scores for the charts", rows and ch.get("sessions_shared") is False, len(rows))
    r = requests.get(f"{BASE}/gw/api/portal/recruiter/candidate/{learner_id}/sessions/{rows[0]['session_id']}/report",
                     headers=R) if rows else None
    check("recruiter: session answers refused until the learner shares them", r is not None and r.status_code == 403,
          getattr(r, "status_code", None))
    pv = requests.put(f"{BASE}/api/auth/privacy", headers=L, json={"share_sessions": True}).json()
    check("privacy: sharing answers keeps the recruiter visibility", pv.get("share_sessions") is True
          and pv.get("recruiter_visible") is True, pv)
    if rows:
        r = requests.get(f"{BASE}/gw/api/portal/recruiter/candidate/{learner_id}/sessions/{rows[0]['session_id']}/report",
                         headers=R)
        check("recruiter: full session report once shared", r.status_code == 200
              and (r.json().get("parts") or [{}])[0].get("coaching") is not None, r.status_code)
        r = requests.get(f"{BASE}/gw/api/portal/recruiter/candidate/{learner_id}/sessions/{rows[0]['session_id']}/report.pdf",
                         headers=R)
        check("recruiter: session report PDF", r.status_code == 200 and r.content[:5] == b"%PDF-", r.status_code)
        r = requests.get(f"{BASE}/gw/api/portal/recruiter/candidate/{learner_id}/report.pdf", headers=R)
        check("recruiter: full progress report PDF", r.status_code == 200 and r.content[:5] == b"%PDF-", r.status_code)
    requests.put(f"{BASE}/api/auth/privacy", headers=L, json={"share_sessions": False})
    c = requests.get(f"{BASE}/gw/api/portal/recruiter/candidates?role=Software%20Developer", headers=R).json()
    me = next((x for x in c["candidates"] if x["user_id"] == learner_id), None)
    check("opted-in learner listed", me is not None)
    if me:
        check("e-mail masked for recruiters", "*" in me["email"] and me["email"] != learner_email, me["email"])
        check("suitability score present", (me.get("suitability") or {}).get("score") is not None, me.get("suitability"))
    r = requests.get(f"{BASE}/gw/api/portal/recruiter/candidate/{learner_id}/recommendations", headers=R).json()
    note = r.get("model_note") or ""
    check("job model states its basis and limits, no invented defaults",
          ("Exploratory" in note or "also matter" in note) or r.get("top_recommendations") == [], note)

    # --- purpose layer: goal before the dashboard, learner categories, workplace track, sharing, screening
    r = requests.put(f"{BASE}/api/auth/goal", headers=L, json={"goal": "Interview Preparation", "target_level": "C1",
                                                                "target_date": "2001-01-01"})
    check("goal: a past target date is refused", r.status_code == 400, r.status_code)
    from datetime import date, timedelta
    r = requests.put(f"{BASE}/api/auth/goal", headers=L, json={"goal": "Interview Preparation", "target_level": "C1",
                                                                "target_date": (date.today() + timedelta(days=90)).isoformat()})
    gu = r.json().get("user", {}) if r.status_code == 200 else {}
    check("goal saved with target level, date, category and workplace track",
          gu.get("goal_set_at") and gu.get("target_level") == "C1" and gu.get("audience") == "tertiary"
          and (gu.get("workplace_track") or {}).get("suggested") is True, {k: gu.get(k) for k in ("goal", "audience", "workplace_track")})
    r = requests.put(f"{BASE}/api/auth/goal", headers=S, json={"goal": "For School", "guardian_consent": True})
    check("school student: guardian agreement recorded", r.status_code == 200 and r.json()["user"]["guardian_consent"])
    d = requests.get(f"{BASE}/api/learning/dashboard", headers=L).json()
    check("dashboard: goal progress and workplace block",
          (d.get("goal") or {}).get("status") in ("on_track", "at_risk", "need_more_sessions", "reached")
          and (d.get("workplace") or {}).get("available") is True, (d.get("goal") or {}).get("status"))
    general_before = d.get("current_level_score")

    with app.app_context():  # the free plan allows one assessment a month: reset the test learner's count
        db.session.execute(db.text(f"DELETE FROM usage_events WHERE user_id = '{learner_id}'"))
        db.session.commit()
    r = requests.post(f"{BASE}/api/session/start", headers=S, json={"part": "part_1", "track": "workplace"})
    check("school students cannot take the workplace track", r.status_code == 403, r.status_code)
    r = requests.post(f"{BASE}/api/session/start", headers=S, json={"part": "part_1"}, timeout=180)
    st_task = r.json().get("task", {}) if r.status_code == 201 else {}
    check("school student's questions are written for secondary learners", st_task.get("audience") == "secondary",
          st_task.get("questions"))

    r = requests.post(f"{BASE}/api/session/start", headers=L, json={"part": "part_1", "track": "workplace"}, timeout=180)
    wtask = r.json().get("task", {}) if r.status_code == 201 else {}
    wsession = r.json().get("session_id") if r.status_code == 201 else None
    check("workplace track: interview task with CEFR workplace scales",
          wtask.get("track") == "workplace" and "interview" in (wtask.get("competencies") or [])
          and len(wtask.get("questions", [])) == 4, {k: wtask.get(k) for k in ("topic", "competencies")})
    check("workplace track: no placement staircase; aimed from the general level",
          not wtask.get("placement") and (wtask.get("level_policy") or {}).get("track") == "workplace",
          wtask.get("level_policy"))
    if wsession:
        speak(answer_for(wtask), "answer_work.wav")
        r = submit(L, wsession, "part_1", "answer_work.wav")
        wa = r.json().get("analysis", {}) if r.status_code == 200 else {}
        check("workplace answer scored with track and scales in the audit",
              (wa.get("audit") or {}).get("track") == "workplace" and (wa.get("audit") or {}).get("competencies"),
              (wa.get("audit") or {}).get("competencies"))
        d = requests.get(f"{BASE}/api/learning/dashboard", headers=L).json()
        check("a workplace answer does not change the general level", d.get("current_level_score") == general_before,
              (general_before, d.get("current_level_score")))
        check("dashboard: workplace level and the interview scale",
              ((d.get("workplace") or {}).get("workplace") or {}).get("level")
              and any(c["key"] == "interview" for c in d["workplace"].get("competencies", [])))
    r = requests.get(f"{BASE}/gw/api/portal/recruiter/candidate/{learner_id}/recommendations",
                     headers=R, params={"role": "Customer Service Representatives", "competencies": "interview,meetings"}).json()
    rows = {x["key"]: x["status"] for x in ((r.get("competency_match") or {}).get("rows") or [])}
    check("recruiter: per-scale match (interview assessed, meetings not assessed yet)",
          rows.get("interview") in ("met", "below") and rows.get("meetings") == "not_assessed", rows)

    r = requests.put(f"{BASE}/api/auth/share", headers=S, json={"enabled": True})
    check("share link: refused for a school student", r.status_code == 403, r.status_code)
    sh = requests.put(f"{BASE}/api/auth/share", headers=L, json={"enabled": True, "settings": {"show_name": False}}).json()
    token = (sh.get("path") or "").split("/")[-1]
    r = requests.get(f"{BASE}/gw/api/portal/public/profile/{token}")
    pub = r.json() if r.status_code == 200 else {}
    check("public profile: levels shown, no e-mail address, initials when the name is hidden",
          r.status_code == 200 and (pub.get("general") or {}).get("level") and learner_email not in r.text
          and "IELTS" in pub.get("statement", ""), {k: pub.get(k) for k in ("name", "general", "workplace")})
    ph = requests.get(f"{BASE}/gw/api/portal/public/profile/{token}/history").json()
    first = ((ph.get("tracks") or {}).get("general") or {}).get("history", [{}])[0]
    check("profile link: score history shown, answers not shared by default",
          ph.get("sessions_shared") is False and first.get("score") is not None and first.get("detail_available") is False)
    r = requests.get(f"{BASE}/gw/api/portal/public/profile/{token}/sessions/{first.get('session_id')}/report")
    check("profile link: a session report is refused until the learner shares answers", r.status_code == 403, r.status_code)
    r = requests.get(f"{BASE}/gw/api/portal/public/profile/{token}/report.pdf")
    check("profile link: scores-only PDF", r.status_code == 200 and r.content[:5] == b"%PDF-", r.status_code)
    requests.put(f"{BASE}/api/auth/share", headers=L, json={"settings": {"show_sessions": True}})
    r = requests.get(f"{BASE}/gw/api/portal/public/profile/{token}/sessions/{first.get('session_id')}/report")
    check("profile link: session report opens once the learner shares answers",
          r.status_code == 200 and (r.json().get("parts") or [{}])[0].get("transcript"), r.status_code)
    sh2 = requests.get(f"{BASE}/api/auth/share", headers=L).json()
    check("share settings: changing one setting keeps the others", sh2["settings"]["show_name"] is False
          and sh2["settings"]["show_sessions"] is True, sh2.get("settings"))
    requests.put(f"{BASE}/api/auth/share", headers=L, json={"enabled": False, "settings": {"show_sessions": False}})
    r = requests.get(f"{BASE}/gw/api/portal/public/profile/{token}")
    check("public profile: the link stops working when turned off", r.status_code == 404, r.status_code)

    # --- a working professional who has only taken the workplace / interview track gets the full dashboard
    pro_id, _, P = make_user("Working Professional", "IELTS")
    created.append(pro_id)
    wsid = str(uuid.uuid4())
    for part, sc in (("part_1", 6.0), ("part_2", 6.5), ("part_3", 6.0)):
        requests.post("http://127.0.0.1:5004/api/learning/update-progress",
                      headers={"X-Internal-Key": os.getenv("INTERNAL_API_KEY", "")},
                      json={"user_id": pro_id, "session_id": wsid, "part": part, "score": sc, "pathway": "IELTS",
                            "weakness": "Linking ideas", "criteria": {"fluency_coherence": sc, "lexical_resource": sc,
                                                                      "grammar": sc - 0.5},
                            "transcript": "QA workplace answer", "question": "QA interview question?", "feedback": "QA",
                            "audit": {"track": "workplace", "competencies": ["interview"]}})
    d = requests.get(f"{BASE}/api/learning/dashboard", headers=P).json()
    wb = (d.get("tracks") or {}).get("workplace") or {}
    check("workplace-only learner: dashboard has the workplace track with its level, criteria and history",
          d.get("default_track") == "workplace" and wb.get("current_level") and wb.get("criteria")
          and len(wb.get("history", [])) == 1 and not d.get("history"), {k: wb.get(k) for k in ("current_level", "sessions")})
    lp = requests.get(f"{BASE}/api/learning/level-path", headers=P, params={"track": "workplace"}).json()
    check("workplace-only learner: level path of the workplace track", lp.get("track") == "workplace"
          and lp.get("status") == "active", {k: lp.get(k) for k in ("track", "status", "working_level")})
    rm = requests.get(f"{BASE}/api/learning/roadmap", headers=P).json()
    check("workplace-only learner: practice plan made", bool(rm.get("tasks")), len(rm.get("tasks") or []))
    jm = requests.get(f"{BASE}/gw/api/portal/jobs/recommendations", headers=P).json()
    check("workplace-only learner: job matches from the workplace level", jm.get("level") and jm.get("basis") == "workplace",
          {k: jm.get(k) for k in ("level", "basis")})

    r = requests.post(f"{BASE}/gw/api/portal/recruiter/screenings", headers=R,
                      json={"candidate_id": school_id, "role_title": "Trainee"})
    check("screening: not possible for a learner who is not visible", r.status_code == 404, r.status_code)
    r = requests.post(f"{BASE}/gw/api/portal/recruiter/screenings", headers=R,
                      json={"candidate_id": learner_id, "role_title": "Customer Service Representative",
                            "job_description": "Answer customer calls and emails, solve billing problems, work in a team.",
                            "competencies": ["interview", "information_exchange"], "required_level": "B2"})
    invite = (r.json().get("invite") or {}) if r.status_code == 201 else {}
    check("screening: recruiter sends a role-specific task", r.status_code == 201 and invite.get("status") == "invited",
          r.status_code)
    mine = requests.get(f"{BASE}/gw/api/portal/student/screenings", headers=L).json().get("screenings", [])
    check("screening: the learner sees the invitation", any(x["id"] == invite.get("id") for x in mine))
    r = requests.post(f"{BASE}/api/session/start", headers=S, json={"part": "part_1", "screening_id": invite.get("id")})
    check("screening: another learner cannot start it", r.status_code == 404, r.status_code)
    r = requests.post(f"{BASE}/api/session/start", headers=L, json={"part": "part_1", "screening_id": invite.get("id")},
                      timeout=180)
    stask = r.json().get("task", {}) if r.status_code == 201 else {}
    check("screening: task generated for the job on the workplace track",
          stask.get("screening") is True and stask.get("track") == "workplace", stask.get("questions"))
    lst = requests.get(f"{BASE}/gw/api/portal/recruiter/screenings", headers=R).json().get("screenings", [])
    check("screening: recruiter sees it as started", any(x["id"] == invite.get("id") and x["status"] == "started" for x in lst))
    r = requests.post(f"{BASE}/api/session/start", headers=L, json={"part": "part_1", "screening_id": invite.get("id")})
    check("screening: it can be started only once", r.status_code in (404, 409), r.status_code)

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
                        f"DELETE FROM level_events WHERE user_id IN ({ids})",
                        f"DELETE FROM screening_invites WHERE candidate_id IN ({ids}) OR recruiter_id IN ({ids})",
                        f"DELETE FROM job_role_requirements WHERE recruiter_id IN ({ids})",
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
